import argparse
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from app.config import settings
from app.services.payroll_engine import (
    ZERO,
    calculate_festival_bonus,
    calculate_performance_bonus,
    calculate_employee_month,
    loss_of_pay_days,
    money,
)


@lru_cache(maxsize=64)
def _read_rows_cached(path: str, modified_ns: int, size_bytes: int) -> list[dict[str, str]]:
    del modified_ns, size_bytes  # Included in the cache key to invalidate edited input files.
    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def read_rows(path: Path) -> list[dict[str, str]]:
    resolved = path.resolve()
    if not settings.payroll_csv_cache:
        with resolved.open(newline="", encoding="utf-8-sig") as source:
            return list(csv.DictReader(source))
    stat = resolved.stat()
    return _read_rows_cached(str(resolved), stat.st_mtime_ns, stat.st_size)


def decimal(value: str | int | Decimal) -> Decimal:
    return Decimal(str(value or "0"))


def group_rows(rows: list[dict[str, str]], key: str) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[row[key]].append(row)
    return grouped


def _latest_effective(rows: list[dict[str, str]], as_of: date, key: str) -> dict[str, dict[str, str]]:
    latest = {}
    for row in rows:
        effective_from = date.fromisoformat(row.get("effective_from") or "1900-01-01")
        if effective_from <= as_of and (row[key] not in latest or effective_from >= date.fromisoformat(latest[row[key]].get("effective_from") or "1900-01-01")):
            latest[row[key]] = row
    return latest


def load_rates(data_dir: Path, as_of: date | None = None) -> dict[str, Decimal]:
    as_of = as_of or date.max
    rows = read_rows(data_dir / "statutory_rates.csv")
    return {name: decimal(row["value"]) for name, row in _latest_effective(rows, as_of, "parameter").items()}


def slabs_for(data_dir: Path, period_end: date) -> list[tuple[Decimal, Decimal | None, Decimal]]:
    financial_year = f"FY{period_end.year}-{str(period_end.year + 1)[-2:]}" if period_end.month >= 4 else f"FY{period_end.year - 1}-{str(period_end.year)[-2:]}"
    rows = [
        row for row in read_rows(data_dir / "tax_slabs.csv")
        if row["financial_year"] == financial_year
        and row["regime"] == "NEW"
        and date.fromisoformat(row.get("effective_from") or "1900-01-01") <= period_end
    ]
    rows_by_id = {}
    for row in rows:
        current = rows_by_id.get(row["slab_id"])
        if current is None or row.get("effective_from", "1900-01-01") >= current.get("effective_from", "1900-01-01"):
            rows_by_id[row["slab_id"]] = row
    return [
        (decimal(row["income_from"]), decimal(row["income_to"]) if row["income_to"] else None, decimal(row["rate_percent"]) / Decimal("100"))
        for row in sorted(rows_by_id.values(), key=lambda item: decimal(item["income_from"]))
    ]


def annual_parameters(data_dir: Path, as_of: date | None = None) -> dict[str, Decimal]:
    as_of = as_of or date.max
    rows = read_rows(data_dir / "tax_parameters.csv")
    return {name: decimal(row["value"]) for name, row in _latest_effective(rows, as_of, "parameter").items()}


def active_salary_components(rows: list[dict[str, str]], as_of: date) -> dict[str, Decimal]:
    components: dict[str, Decimal] = {}
    for row in rows:
        start = date.fromisoformat(row["effective_from"])
        end = date.fromisoformat(row["effective_to"]) if row["effective_to"] else None
        if start <= as_of and (end is None or end >= as_of):
            components[row["component_id"]] = decimal(row.get("monthly_amount") or row.get("amount"))
    return components


def load_adjustments(data_dir: Path) -> dict[tuple[str, str], dict[str, Decimal]]:
    path = data_dir / "payroll_adjustments.csv"
    if path.exists():
        adjustments: dict[tuple[str, str], dict[str, Decimal]] = {}
        for row in read_rows(path):
            adjustments[(row["run_id"], row["employee_id"])] = {
                "sales_incentive": decimal(row.get("sales_incentive")),
                "spot_award": decimal(row.get("spot_award")),
                "other_deductions": decimal(row.get("other_deductions")),
            }
        return adjustments
    source = data_dir / "payroll_items.csv"
    if not source.exists():
        return {}
    adjustments = {}
    for row in read_rows(source):
        sales = decimal(row.get("variable_pay")) if row.get("variable_pay_type") == "Sales Incentive" else ZERO
        spot = decimal(row.get("variable_pay")) if row.get("variable_pay_type") == "Spot Award" else ZERO
        other = decimal(row.get("other_deductions"))
        if sales or spot or other:
            adjustments[(row["run_id"], row["employee_id"])] = {
                "sales_incentive": sales,
                "spot_award": spot,
                "other_deductions": other,
            }
    return adjustments


def calculate_variable_pay(
    run: dict[str, str],
    employee_id: str,
    monthly_fixed: Decimal,
    reviews: dict[tuple[str, str], dict[str, str]],
    employee: dict[str, str],
    role: dict[str, str],
) -> tuple[Decimal, str]:
    period_start = date.fromisoformat(run["period_start"])
    period_end = date.fromisoformat(run["period_end"])
    if period_start.month == 4:
        review = reviews.get((employee_id, str(period_start.year)))
        if review is None:
            return ZERO, ""
        amount = calculate_performance_bonus(
            monthly_fixed,
            review["performance_rating"],
            date.fromisoformat(employee["hire_date"]),
            period_end,
        )
        return amount, ("Performance Bonus" if amount > ZERO else "")

    amount = calculate_festival_bonus(
        "Permanent" if employee["employment_type"].casefold() == "permanent" else employee["employment_type"],
        date.fromisoformat(employee["hire_date"]),
        int(role["level"]),
        period_start,
    )
    return amount, ("Festival Bonus" if amount > ZERO else "")

def calculate_rows(
    data_dir: Path,
    runs: list[dict[str, str]] | None = None,
    rule_overrides: dict | None = None,
) -> list[dict[str, str]]:
    attendance = read_rows(data_dir / "attendance.csv")
    employees = {row["employee_id"]: row for row in read_rows(data_dir / "employees.csv")}
    roles = {row["role_id"]: row for row in read_rows(data_dir / "roles.csv")}
    structures = group_rows(read_rows(data_dir / "salary_structures.csv"), "employee_id")
    assignments = group_rows(read_rows(data_dir / "employee_assignments.csv"), "employee_id")
    monthly_attendance = group_rows(attendance, "employee_id")
    review_rows = read_rows(data_dir / "performance_reviews.csv")
    reviews = {(row["employee_id"], row["review_year"]): row for row in review_rows}
    adjustments = load_adjustments(data_dir)
    slab_cache: dict[str, list[tuple[Decimal, Decimal | None, Decimal]]] = {}
    outputs = []

    for run in runs if runs is not None else read_rows(data_dir / "payroll_runs.csv"):
        period_start = date.fromisoformat(run["period_start"])
        period_end = date.fromisoformat(run["period_end"])
        rates = rule_overrides["rates"] if rule_overrides else load_rates(data_dir, period_end)
        parameters = rule_overrides["tax_parameters"] if rule_overrides else annual_parameters(data_dir, period_end)
        for employee_id, employee in employees.items():
            hire_date = date.fromisoformat(employee["hire_date"])
            exit_date = date.fromisoformat(employee["exit_date"]) if employee["exit_date"] else period_end
            employed_start = max(period_start, hire_date)
            employed_end = min(period_end, exit_date)
            if employed_start > employed_end:
                continue
            active_assignments = [
                item for item in assignments[employee_id]
                if date.fromisoformat(item["effective_from"]) <= employed_end
                and (not item["effective_to"] or date.fromisoformat(item["effective_to"]) >= employed_end)
            ]
            if len(active_assignments) != 1:
                raise ValueError(f"Expected one active assignment for {employee_id} on {employed_end}")
            role_id = active_assignments[0]["role_id"]
            calendar_days = (period_end - period_start).days + 1
            days_employed = (employed_end - employed_start).days + 1
            month_attendance = [
                item for item in monthly_attendance[employee_id]
                if period_start <= date.fromisoformat(item["attendance_date"]) <= period_end
            ]
            lop = loss_of_pay_days([item["status"] for item in month_attendance])
            payable_days = max(ZERO, Decimal(days_employed) - lop)
            components = active_salary_components(structures[employee_id], employed_start)
            monthly_fixed = sum(components.values(), ZERO)
            eligible = roles[role_id]["overtime_eligible"] == "Y"
            hours = sum((decimal(item.get("overtime_hours", "0")) for item in month_attendance), ZERO)
            variable, vp_type = calculate_variable_pay(run, employee_id, monthly_fixed, reviews, employee, roles[role_id])
            adjustment = adjustments.get((run["run_id"], employee_id), {})
            sales = adjustment.get("sales_incentive", ZERO)
            spot = adjustment.get("spot_award", ZERO)
            other_deductions = adjustment.get("other_deductions", ZERO)
            variable = money(variable + sales + spot)
            if sales > ZERO:
                vp_type = "Sales Incentive"
            elif spot > ZERO:
                vp_type = "Spot Award"
            esi_eligible = employee["employment_type"].casefold() == "permanent" and monthly_fixed <= rates["ESI_WAGE_LIMIT"]
            year_key = f"{period_end.year}-{period_end.month}"
            if year_key not in slab_cache:
                slab_cache[year_key] = rule_overrides["slabs"] if rule_overrides else slabs_for(data_dir, period_end)
            result = calculate_employee_month(
                components,
                payable_days,
                calendar_days,
                hours,
                eligible,
                employee["pf_applicable"] == "Y",
                esi_eligible,
                variable,
                rates,
                slab_cache[year_key],
                parameters,
                other_deductions=other_deductions,
            )
            outputs.append({
                "run_id": run["run_id"],
                "employee_id": employee_id,
                "employee_name": employee["full_name"],
                "period_start": run["period_start"],
                "period_end": run["period_end"],
                "loss_of_pay_days": str(lop),
                "monthly_fixed_gross": str(result["monthly_fixed_gross"]),
                "earned_fixed_pay": str(result["earned_fixed_pay"]),
                "basic": str(result.get("earned_basic", ZERO)),
                "hra": str(result.get("earned_hra", ZERO)),
                "conveyance": str(result.get("earned_conv", ZERO)),
                "medical": str(result.get("earned_med", ZERO)),
                "special_allowance": str(result.get("earned_special", ZERO)),
                "overtime_hours_paid": str(result["overtime_hours_paid"]),
                "overtime_pay": str(result["overtime_pay"]),
                "variable_pay": str(result["variable_pay"]),
                "variable_pay_type": vp_type,
                "gross_pay": str(result["gross_pay"]),
                "pf_employee": str(result["pf_employee"]),
                "esi_employee": str(result["esi_employee"]),
                "professional_tax": str(result["professional_tax"]),
                "tds": str(result["tds"]),
                "other_deductions": str(result["other_deductions"]),
                "total_deductions": str(result["total_deductions"]),
                "net_pay": str(result["net_pay"]),
            })
    return outputs


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(
            output,
            fieldnames=["run_id", "employee_id", "gross_pay", "total_deductions", "net_pay"],
            extrasaction="ignore",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=Path("03_Data/csv"))
    parser.add_argument("--output", type=Path, default=Path("reports/payroll_calculated.csv"))
    args = parser.parse_args()
    rows = calculate_rows(args.data_dir)
    write_csv(args.output, rows)
    print(f"Wrote {len(rows)} payroll rows to {args.output}")


if __name__ == "__main__":
    main()
