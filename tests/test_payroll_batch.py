import csv
from datetime import date
from decimal import Decimal

from app.services.payroll_batch import (
    active_salary_components,
    annual_parameters,
    group_rows,
    load_adjustments,
    load_rates,
    read_rows,
    slabs_for,
)


def write_csv(path, headers, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=headers, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def test_payroll_batch_csv_helpers_handle_bom_decimals_and_grouping(tmp_path):
    source = tmp_path / "rows.csv"
    source.write_text("\ufeffemployee_id,amount\nEMP1,12.50\nEMP1,3.00\nEMP2,7\n", encoding="utf-8")

    rows = read_rows(source)

    assert rows[0]["employee_id"] == "EMP1"
    assert group_rows(rows, "employee_id")["EMP1"] == rows[:2]


def test_tax_rule_loaders_select_effective_rates_and_parameters(tmp_path):
    write_csv(tmp_path / "statutory_rates.csv", ["parameter", "value", "effective_from"], [
        {"parameter": "PF_RATE", "value": "10", "effective_from": "2025-04-01"},
        {"parameter": "PF_RATE", "value": "12", "effective_from": "2025-07-01"},
    ])
    write_csv(tmp_path / "tax_parameters.csv", ["parameter", "value", "effective_from"], [
        {"parameter": "standard_deduction", "value": "50000", "effective_from": "2025-04-01"},
        {"parameter": "standard_deduction", "value": "75000", "effective_from": "2025-07-01"},
    ])

    assert load_rates(tmp_path, date(2025, 8, 1)) == {"PF_RATE": Decimal("12")}
    assert annual_parameters(tmp_path, date(2025, 8, 1)) == {"standard_deduction": Decimal("75000")}


def test_tax_slabs_filter_by_financial_year_and_regime(tmp_path):
    write_csv(tmp_path / "tax_slabs.csv", [
        "slab_id", "financial_year", "regime", "income_from", "income_to", "rate_percent", "effective_from",
    ], [
        {"slab_id": "S1", "financial_year": "FY2025-26", "regime": "NEW", "income_from": "0", "income_to": "400000", "rate_percent": "0", "effective_from": "2025-04-01"},
        {"slab_id": "S2", "financial_year": "FY2025-26", "regime": "OLD", "income_from": "0", "income_to": "250000", "rate_percent": "0", "effective_from": "2025-04-01"},
        {"slab_id": "S3", "financial_year": "FY2026-27", "regime": "NEW", "income_from": "0", "income_to": "400000", "rate_percent": "0", "effective_from": "2026-04-01"},
    ])

    assert slabs_for(tmp_path, date(2025, 4, 30)) == [(Decimal("0"), Decimal("400000"), Decimal("0"))]


def test_active_salary_components_supports_monthly_and_integrated_data_shapes():
    rows = [
        {"component_id": "BASIC", "effective_from": "2025-01-01", "effective_to": "", "monthly_amount": "30000"},
        {"component_id": "HRA", "effective_from": "2025-01-01", "effective_to": "", "amount": "15000"},
        {"component_id": "OLD", "effective_from": "2024-01-01", "effective_to": "2024-12-31", "amount": "5000"},
    ]

    assert active_salary_components(rows, date(2025, 6, 1)) == {
        "BASIC": Decimal("30000"),
        "HRA": Decimal("15000"),
    }


def test_adjustment_loader_combines_sales_spot_and_deductions(tmp_path):
    write_csv(tmp_path / "payroll_adjustments.csv", [
        "run_id", "employee_id", "sales_incentive", "spot_award", "other_deductions",
    ], [{
        "run_id": "PR-2025-04", "employee_id": "EMP0001", "sales_incentive": "5000",
        "spot_award": "1000", "other_deductions": "250",
    }])

    assert load_adjustments(tmp_path) == {
        ("PR-2025-04", "EMP0001"): {
            "sales_incentive": Decimal("5000"),
            "spot_award": Decimal("1000"),
            "other_deductions": Decimal("250"),
        }
    }
