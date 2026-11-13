from decimal import Decimal, ROUND_HALF_UP
from collections.abc import Mapping
from datetime import date


ZERO = Decimal("0")
CENT = Decimal("0.01")


def money(value: Decimal | str | int) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def prorate(monthly_amount: Decimal, payable_days: Decimal, calendar_days: int) -> Decimal:
    if calendar_days < 1:
        raise ValueError("calendar_days must be positive")
    if payable_days < ZERO or payable_days > calendar_days:
        raise ValueError("payable_days must be within the calendar month")
    return money(monthly_amount * payable_days / Decimal(calendar_days))


def loss_of_pay_days(statuses: list[str]) -> Decimal:
    days = ZERO
    for status in statuses:
        if status in {"ABSENT_LOP", "UNPAID_LEAVE"}:
            days += Decimal("1")
        elif status == "HALF_DAY_UNPAID":
            days += Decimal("0.5")
    return days


def overtime_hours(hours: Decimal, eligible: bool, cap: Decimal) -> Decimal:
    if hours < ZERO:
        raise ValueError("overtime hours cannot be negative")
    return min(hours, cap) if eligible else ZERO


def calculate_overtime_pay(monthly_fixed_gross: Decimal, hours: Decimal, divisor: Decimal, multiplier: Decimal) -> Decimal:
    if divisor <= ZERO or min(monthly_fixed_gross, hours, multiplier) < ZERO:
        raise ValueError("overtime inputs must be non-negative and divisor must be positive")
    return money(monthly_fixed_gross / divisor * hours * multiplier)


def calculate_percentage_deduction(wage_base: Decimal, rate: Decimal, ceiling: Decimal | None = None) -> Decimal:
    base = min(wage_base, ceiling) if ceiling is not None else wage_base
    return money(base * rate)


def calculate_esi(gross_pay: Decimal, rate: Decimal, eligible: bool) -> Decimal:
    if not eligible:
        return ZERO
    return calculate_percentage_deduction(gross_pay, rate)


def calculate_professional_tax(gross_pay: Decimal, threshold: Decimal, amount: Decimal) -> Decimal:
    return money(amount) if gross_pay >= threshold else ZERO


def calculate_performance_bonus(monthly_fixed_gross: Decimal, rating: str, hire_date: date, period_end: date) -> Decimal:
    rates = {"3": Decimal("0.24"), "4": Decimal("0.54"), "5": Decimal("0.78")}
    if period_end.month != 4 or rating not in rates:
        return ZERO
    anniversary = period_end.replace(year=period_end.year - 1)
    if hire_date > anniversary:
        return ZERO
    return money(monthly_fixed_gross * rates[rating])


def calculate_festival_bonus(employment_type: str, hire_date: date, role_level: int, period_start: date) -> Decimal:
    if period_start != date(2025, 10, 1) or employment_type != "Permanent" or hire_date >= date(2025, 8, 1):
        return ZERO
    amounts = {1: Decimal("5000"), 2: Decimal("5000"), 3: Decimal("7500"), 4: Decimal("10000"), 5: Decimal("10000"), 6: Decimal("10000"), 7: Decimal("10000")}
    return amounts.get(role_level, ZERO)


def _annual_tax_raw(taxable_income: Decimal, slabs: list[tuple[Decimal, Decimal | None, Decimal]], rebate_limit: Decimal, cess_rate: Decimal) -> Decimal:
    tax = ZERO
    for lower, upper, rate in sorted(slabs, key=lambda slab: slab[0]):
        upper_bound = taxable_income if upper is None else min(taxable_income, upper)
        tax += max(ZERO, upper_bound - lower) * rate
    if taxable_income <= rebate_limit:
        tax = ZERO
    elif taxable_income > rebate_limit:
        tax = min(tax, taxable_income - rebate_limit)
    return tax * (Decimal("1") + cess_rate)


def calculate_annual_tax(taxable_income: Decimal, slabs: list[tuple[Decimal, Decimal | None, Decimal]], rebate_limit: Decimal, cess_rate: Decimal) -> Decimal:
    return money(_annual_tax_raw(taxable_income, slabs, rebate_limit, cess_rate))


def calculate_projected_tax_withholding(
    monthly_fixed_pay: Decimal,
    variable_pay: Decimal,
    standard_deduction: Decimal,
    slabs: list[tuple[Decimal, Decimal | None, Decimal]],
    rebate_limit: Decimal,
    cess_rate: Decimal,
    months: int = 12,
    payable_days: Decimal = Decimal("1"),
    calendar_days: int = 1,
) -> Decimal:
    if months < 1 or calendar_days < 1:
        raise ValueError("months and calendar_days must be positive")
    annual_income = max(ZERO, monthly_fixed_pay * Decimal(months) - standard_deduction)
    projected_tax = _annual_tax_raw(annual_income, slabs, rebate_limit, cess_rate)
    monthly_tds = money(projected_tax / Decimal(months) * payable_days / Decimal(calendar_days))
    variable_income = max(ZERO, variable_pay)
    if variable_income > ZERO:
        variable_tax = money(
            _annual_tax_raw(annual_income + variable_income, slabs, rebate_limit, cess_rate) - projected_tax
        )
        monthly_tds = money(monthly_tds + variable_tax)
    return monthly_tds


def apply_deduction_cap(
    gross_pay: Decimal,
    pf_employee: Decimal,
    esi_employee: Decimal,
    professional_tax: Decimal,
    tds: Decimal,
    other_deductions: Decimal,
) -> tuple[Decimal, Decimal, Decimal]:
    """If deductions exceed 85% of gross, drop loan recovery and cap TDS."""
    statutory = pf_employee + esi_employee + professional_tax
    total = money(statutory + tds + other_deductions)
    cap = money(gross_pay * Decimal("0.85"))
    if total <= cap:
        return tds, money(other_deductions), total
    tds = money(max(ZERO, cap - statutory))
    other = ZERO
    return tds, other, money(statutory + tds + other)


def calculate_employee_month(
    monthly_components: Mapping[str, Decimal],
    payable_days: Decimal,
    calendar_days: int,
    overtime_hours_paid: Decimal,
    overtime_eligible: bool,
    pf_applicable: bool,
    esi_eligible: bool,
    variable_pay: Decimal,
    rates: Mapping[str, Decimal],
    slabs: list[tuple[Decimal, Decimal | None, Decimal]],
    tax_parameters: Mapping[str, Decimal],
    other_deductions: Decimal = ZERO,
) -> dict[str, Decimal]:
    payable_days = max(ZERO, min(payable_days, Decimal(calendar_days)))
    earned_components = {
        name: prorate(amount, payable_days, calendar_days)
        for name, amount in monthly_components.items()
    }
    monthly_fixed = sum(monthly_components.values(), ZERO)
    earned_fixed = sum(earned_components.values(), ZERO)
    basic = earned_components.get("BASIC", ZERO)
    paid_hours = overtime_hours(overtime_hours_paid, overtime_eligible, rates["OT_MONTHLY_CAP_HOURS"])
    overtime_pay = calculate_overtime_pay(
        monthly_fixed, paid_hours, rates["WORKING_HOURS_PER_MONTH"], rates["OT_MULTIPLIER"]
    )
    gross = money(earned_fixed + overtime_pay + variable_pay)
    pf = calculate_percentage_deduction(
        basic, rates["PF_EMPLOYEE_RATE"] / 100, rates["PF_WAGE_CEILING"]
    ) if pf_applicable else ZERO
    esi = calculate_esi(gross, rates["ESI_EMPLOYEE_RATE"] / 100, esi_eligible)
    professional_tax = calculate_professional_tax(
        gross, rates["PT_GROSS_THRESHOLD"], rates["PT_MONTHLY"]
    )
    income_tax = calculate_projected_tax_withholding(
        monthly_fixed,
        variable_pay,
        tax_parameters["standard_deduction"],
        slabs,
        tax_parameters["rebate_threshold_taxable"],
        tax_parameters["health_education_cess_percent"] / 100,
        payable_days=payable_days,
        calendar_days=calendar_days,
    )
    income_tax, other, deductions = apply_deduction_cap(
        gross, pf, esi, professional_tax, income_tax, other_deductions
    )
    return {
        **{f"earned_{name.lower()}": amount for name, amount in earned_components.items()},
        "monthly_fixed_gross": money(monthly_fixed),
        "earned_fixed_pay": money(earned_fixed),
        "overtime_hours_paid": paid_hours,
        "overtime_pay": overtime_pay,
        "variable_pay": money(variable_pay),
        "gross_pay": gross,
        "pf_employee": pf,
        "esi_employee": esi,
        "professional_tax": professional_tax,
        "tds": income_tax,
        "other_deductions": other,
        "total_deductions": deductions,
        "net_pay": money(gross - deductions),
    }
