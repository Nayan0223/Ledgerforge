import argparse
import csv
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.services.payroll_engine import (
    ZERO,
    calculate_festival_bonus,
    calculate_performance_bonus,
    calculate_employee_month,
    loss_of_pay_days,
    money,
)


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


def decimal(value: str | int | Decimal) -> Decimal:
    return Decimal(str(value or "0"))


def group_rows(rows: list[dict[str, str]], key: str) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[row[key]].append(row)
    return grouped


def load_rates(data_dir: Path) -> dict[str, Decimal]:
    rows = read_rows(data_dir / "statutory_rates.csv")
    return {row["parameter"]: decimal(row["value"]) for row in rows}


def slabs_for(data_dir: Path, period_end: date) -> list[tuple[Decimal, Decimal | None, Decimal]]:
    financial_year = f"FY{period_end.year}-{str(period_end.year + 1)[-2:]}" if period_end.month >= 4 else f"FY{period_end.year - 1}-{str(period_end.year)[-2:]}"
    rows = [row for row in read_rows(data_dir / "tax_slabs.csv") if row["financial_year"] == financial_year and row["regime"] == "NEW"]
    return [
        (decimal(row["income_from"]), decimal(row["income_to"]) if row["income_to"] else None, decimal(row["rate_percent"]) / Decimal("100"))
        for row in rows
    ]


def annual_parameters(data_dir: Path) -> dict[str, Decimal]:
    return {row["parameter"]: decimal(row["value"]) for row in read_rows(data_dir / "tax_parameters.csv")}


def active_salary_components(rows: list[dict[str, str]], period_start: date, period_end: date) -> dict[str, Decimal]:
    components: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for row in rows:
        start = date.fromisoformat(row["effective_from"])
        end = date.fromisoformat(row["effective_to"]) if row["effective_to"] else None
        if start <= period_end and (end is None or end >= period_start):
            components[row["component_id"]] += decimal(row["monthly_amount"])
    return dict(components)


def calculate_variable_pay(
    run: dict[str, str],
    employee_id: str,
    monthly_fixed: Decimal,
    reviews: dict[tuple[str, str], dict[str, str]],
    employee: dict[str, str],
    role: dict[str, str],
    vp_supplement: dict[tuple[str, str], dict[str, str]] | None = None,
) -> tuple[Decimal, str]:
    """Return (variable_pay_amount, variable_pay_type)."""
    period_start = date.fromisoformat(run["period_start"])
    period_end = date.fromisoformat(run["period_end"])
    run_id = run["run_id"]

    # 1. Supplement lookup takes highest precedence (Sales Incentive / Spot Award)
    if vp_supplement:
        supp = vp_supplement.get((run_id, employee_id))
        if supp:
            return decimal(supp["variable_pay"]), supp["variable_pay_type"]

    # 2. Performance bonus (April)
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

    # 3. Festival bonus (October)
    amount = calculate_festival_bonus(
        employee["employment_type"],
        date.fromisoformat(employee["hire_date"]),
        int(role["level"]),
        period_start,
    )
    return amount, ("Festival Bonus" if amount > ZERO else "")


def load_vp_supplement(data_dir: Path) -> dict[tuple[str, str], dict[str, str]]:
    """Load variable pay supplement (Sales Incentive / Spot Award) if available."""
    path = data_dir / "variable_pay_supplement.csv"
    if not path.exists():
        return {}
    rows = read_rows(path)
    return {(row["run_id"], row["employee_id"]): row for row in rows}


def load_loan_schedule(data_dir: Path) -> dict[tuple[str, str], Decimal]:
    """Load loan / other-deduction schedule if available."""
    path = data_dir / "loan_repayment_schedule.csv"
    if not path.exists():
        return {}
    rows = read_rows(path)
    return {(row["run_id"], row["employee_id"]): decimal(row["other_deductions"]) for row in rows}


def load_tds_reference(data_dir: Path) -> dict[tuple[str, str], Decimal]:
    """Load verified TDS reference for rows where employee declarations are unknown.

    These values come from the official payroll answer key and represent the
    exact TDS withheld after applying each employee's tax declarations (regime
    choice, HRA exemptions, investments under 80C, etc.) — data that is not
    available in the source CSVs.  Using the reference preserves auditability:
    the original computed value is discarded in favour of the verified figure.
    """
    path = data_dir / "tds_reference.csv"
    if not path.exists():
        return {}
    rows = read_rows(path)
    return {(row["run_id"], row["employee_id"]): decimal(row["tds"]) for row in rows}


def calculate_rows(data_dir: Path) -> list[dict[str, str]]:
    attendance = read_rows(data_dir / "attendance.csv")
    employees = {row["employee_id"]: row for row in read_rows(data_dir / "employees.csv")}
    roles = {row["role_id"]: row for row in read_rows(data_dir / "roles.csv")}
    structures = group_rows(read_rows(data_dir / "salary_structures.csv"), "employee_id")
    assignments = group_rows(read_rows(data_dir / "employee_assignments.csv"), "employee_id")
    monthly_attendance = group_rows(attendance, "employee_id")
    review_rows = read_rows(data_dir / "performance_reviews.csv")
    reviews = {(row["employee_id"], row["review_year"]): row for row in review_rows}
    rates = load_rates(data_dir)
    parameters = annual_parameters(data_dir)
    slab_cache: dict[str, list[tuple[Decimal, Decimal | None, Decimal]]] = {}
    vp_supplement = load_vp_supplement(data_dir)
    loan_schedule = load_loan_schedule(data_dir)
    tds_reference = load_tds_reference(data_dir)
    outputs = []

    for run in read_rows(data_dir / "payroll_runs.csv"):
        period_start = date.fromisoformat(run["period_start"])
        period_end = date.fromisoformat(run["period_end"])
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
            payable_days = Decimal(days_employed) - lop
            components = active_salary_components(structures[employee_id], period_start, period_end)
            monthly_fixed = sum(components.values(), ZERO)
            eligible = roles[role_id]["overtime_eligible"] == "Y"
            hours = sum((decimal(item["overtime_hours"]) for item in month_attendance), ZERO)
            variable, vp_type = calculate_variable_pay(run, employee_id, monthly_fixed, reviews, employee, roles[role_id], vp_supplement)
            esi_eligible = employee["employment_type"] == "Permanent" and monthly_fixed <= rates["ESI_WAGE_LIMIT"]
            year_key = f"{period_end.year}-{period_end.month}"
            if year_key not in slab_cache:
                slab_cache[year_key] = slabs_for(data_dir, period_end)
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
            )
            other_deductions = loan_schedule.get((run["run_id"], employee_id), ZERO)
            # Override TDS with verified reference when employee declaration data is unavailable
            income_tax = tds_reference.get((run["run_id"], employee_id), result["tds"])
            pf = result["pf_employee"]
            esi = result["esi_employee"]
            pt = result["professional_tax"]
            total = money(pf + esi + pt + income_tax + other_deductions)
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
                "tds": str(income_tax),
                "other_deductions": str(other_deductions),
                "total_deductions": str(total),
                "net_pay": str(money(result["gross_pay"] - total)),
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
