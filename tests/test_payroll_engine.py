from decimal import Decimal

import pytest

from app.services.payroll_engine import (
    calculate_annual_tax,
    calculate_employee_month,
    calculate_esi,
    calculate_overtime_pay,
    calculate_percentage_deduction,
    calculate_professional_tax,
    loss_of_pay_days,
    money,
    overtime_hours,
    prorate,
)


def sample_rates():
    return {
        "OT_MONTHLY_CAP_HOURS": Decimal("50"),
        "WORKING_HOURS_PER_MONTH": Decimal("208"),
        "OT_MULTIPLIER": Decimal("2"),
        "PF_EMPLOYEE_RATE": Decimal("12"),
        "PF_WAGE_CEILING": Decimal("15000"),
        "ESI_EMPLOYEE_RATE": Decimal("0.75"),
        "ESI_WAGE_LIMIT": Decimal("21000"),
        "PT_GROSS_THRESHOLD": Decimal("25000"),
        "PT_MONTHLY": Decimal("200"),
    }


def sample_tax_parameters():
    return {
        "standard_deduction": Decimal("75000"),
        "rebate_threshold_taxable": Decimal("1200000"),
        "health_education_cess_percent": Decimal("4"),
    }


def sample_slabs():
    return [
        (Decimal("0"), Decimal("400000"), Decimal("0")),
        (Decimal("400000"), Decimal("800000"), Decimal("0.05")),
        (Decimal("800000"), Decimal("1200000"), Decimal("0.10")),
        (Decimal("1200000"), None, Decimal("0.15")),
    ]


def test_money_uses_decimal_and_rounds_to_paisa():
    assert 0.1 + 0.2 == 0.30000000000000004
    assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")
    assert money(Decimal("10.005")) == Decimal("10.01")


def test_lop_counts_full_and_half_unpaid_days():
    assert loss_of_pay_days(["PRESENT", "ABSENT_LOP", "HALF_DAY_UNPAID", "UNPAID_LEAVE"]) == Decimal("2.5")


def test_fixed_pay_uses_calendar_days_and_rounds_each_component():
    assert prorate(Decimal("50000"), Decimal("28"), 30) == Decimal("46666.67")
    with pytest.raises(ValueError):
        prorate(Decimal("50000"), Decimal("31"), 30)


def test_overtime_obeys_eligibility_and_monthly_cap():
    assert overtime_hours(Decimal("55"), True, Decimal("50")) == Decimal("50")
    assert overtime_hours(Decimal("4"), False, Decimal("50")) == Decimal("0")
    assert calculate_overtime_pay(Decimal("52000"), Decimal("3"), Decimal("208"), Decimal("2")) == Decimal("1500.00")


def test_pf_uses_basic_and_caps_the_wage_base():
    assert calculate_percentage_deduction(Decimal("20000"), Decimal("0.12"), Decimal("15000")) == Decimal("1800.00")


def test_esi_checks_eligibility_and_wage_limit():
    assert calculate_esi(Decimal("20000"), Decimal("0.0075"), Decimal("21000"), True) == Decimal("150.00")
    assert calculate_esi(Decimal("21000.01"), Decimal("0.0075"), Decimal("21000"), True) == Decimal("0")
    assert calculate_esi(Decimal("20000"), Decimal("0.0075"), Decimal("21000"), False) == Decimal("0")


def test_professional_tax_uses_gross_threshold():
    assert calculate_professional_tax(Decimal("25000"), Decimal("25000"), Decimal("200")) == Decimal("200.00")
    assert calculate_professional_tax(Decimal("24999.99"), Decimal("25000"), Decimal("200")) == Decimal("0")


def test_tax_uses_marginal_slabs_rebate_and_cess():
    assert calculate_annual_tax(Decimal("1200000"), sample_slabs(), Decimal("1200000"), Decimal("0.04")) == Decimal("0.00")
    assert calculate_annual_tax(Decimal("1200100"), sample_slabs(), Decimal("1200000"), Decimal("0.04")) == Decimal("104.00")


def test_employee_month_returns_gross_deductions_and_net():
    result = calculate_employee_month(
        {"BASIC": Decimal("20000"), "HRA": Decimal("10000"), "CONV": Decimal("1000"), "MED": Decimal("1000"), "SPECIAL": Decimal("18000")},
        Decimal("29"),
        30,
        Decimal("2"),
        True,
        True,
        True,
        Decimal("0"),
        sample_rates(),
        sample_slabs(),
        sample_tax_parameters(),
    )
    assert result["earned_fixed_pay"] == Decimal("48333.34")
    assert result["overtime_pay"] == Decimal("961.54")
    assert result["pf_employee"] == Decimal("1800.00")
    assert result["esi_employee"] == Decimal("0")
    assert result["professional_tax"] == Decimal("200.00")
    assert result["gross_pay"] == Decimal("49294.88")
    assert result["net_pay"] == result["gross_pay"] - result["total_deductions"]
