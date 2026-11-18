from datetime import date, datetime, time
from decimal import Decimal
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PageItem = TypeVar("PageItem")


class PageOut(BaseModel, Generic[PageItem]):
    items: list[PageItem]
    total: int
    page: int
    size: int
    pages: int


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 1800


class TaxSlabOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slab_id: str
    regime: str
    financial_year: str
    income_from: Decimal
    income_to: Decimal | None
    rate_percent: Decimal
    effective_from: date
    note: str | None = None


class TaxSlabRateUpdate(BaseModel):
    rate_percent: Decimal = Field(ge=0, le=100, max_digits=7, decimal_places=4)
    effective_from: date
    note: str | None = Field(None, max_length=300)


class StatutoryEmployeeRow(BaseModel):
    employee_id: str
    pf_employee: Decimal
    pf_employer: Decimal
    pf_total: Decimal
    esi_employee: Decimal
    esi_employer: Decimal
    esi_total: Decimal
    tds: Decimal


class StatutoryTotals(BaseModel):
    pf_employee: Decimal
    pf_employer: Decimal
    pf_total: Decimal
    esi_employee: Decimal
    esi_employer: Decimal
    esi_total: Decimal
    tds: Decimal


class StatutoryReportOut(BaseModel):
    period: str
    run_id: str
    run_status: str
    employees: list[StatutoryEmployeeRow]
    employees_total: int
    page: int
    size: int
    pages: int
    totals: StatutoryTotals


class TrialBalanceAccount(BaseModel):
    account_code: str
    account_name: str
    account_type: str
    normal_balance: str
    parent_code: str | None
    is_group: bool
    is_active: bool
    opening_debit_balance: Decimal
    opening_credit_balance: Decimal
    period_debits: Decimal
    period_credits: Decimal
    closing_debit_balance: Decimal
    closing_credit_balance: Decimal


class TrialBalanceTotals(BaseModel):
    opening_debit_balance: Decimal
    opening_credit_balance: Decimal
    period_debits: Decimal
    period_credits: Decimal
    closing_debit_balance: Decimal
    closing_credit_balance: Decimal
    mismatches: int


class TrialBalanceOut(BaseModel):
    start_date: date
    end_date: date
    accounts: list[TrialBalanceAccount]
    totals: TrialBalanceTotals


class StatementAccount(BaseModel):
    account_code: str
    account_name: str
    parent_code: str | None
    balance: Decimal


class StatementGroupTotal(BaseModel):
    account_code: str
    account_name: str
    balance: Decimal


class ProfitAndLossOut(BaseModel):
    start_date: date
    end_date: date
    revenue: Decimal
    expenses: Decimal
    net_profit: Decimal
    income_accounts: list[StatementAccount]
    expense_accounts: list[StatementAccount]
    group_totals: list[StatementGroupTotal]


class BalanceSheetOut(BaseModel):
    as_of: date
    assets: list[StatementAccount]
    liabilities: list[StatementAccount]
    equity: list[StatementAccount]
    group_totals: list[StatementGroupTotal]
    total_assets: Decimal
    total_liabilities: Decimal
    total_equity: Decimal
    current_profit: Decimal
    liabilities_equity_and_profit: Decimal
    difference: Decimal
    balanced: bool


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    department_id: str
    department_name: str
    cost_center: str
    description: str | None = None


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role_id: str
    role_title: str
    job_family: str
    level: int
    overtime_eligible: str
    grade: str


class EmployeeBase(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=200)
    work_email: EmailStr
    phone: str | None = Field(None, max_length=30)
    department_id: str
    role_id: str
    manager_id: str | None = None
    hire_date: date
    work_location: str = "Bengaluru"
    work_mode: str = "HYBRID"
    employment_type: str = "PERMANENT"
    city: str = "Bengaluru"
    state: str = "Karnataka"

    @field_validator("full_name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("full_name must not be empty")
        return stripped


class EmployeeCreate(EmployeeBase):
    employee_id: str | None = None
    date_of_birth: date | None = None
    gender: str | None = None


class EmployeeUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=200)
    work_email: EmailStr | None = None
    phone: str | None = None
    department_id: str | None = None
    role_id: str | None = None
    manager_id: str | None = None
    work_location: str | None = None
    work_mode: str | None = None
    employment_status: str | None = None


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    employee_id: str
    full_name: str
    work_email: str
    phone: str | None
    department_id: str
    role_id: str
    manager_id: str | None
    hire_date: date
    exit_date: date | None
    employment_status: str
    work_location: str
    work_mode: str
    is_active: bool


class EmployeeListOut(BaseModel):
    items: list[EmployeeOut]
    total: int
    page: int
    size: int
    pages: int


class SalaryComponentAmount(BaseModel):
    component_id: str
    component_code: str
    component_name: str
    component_type: str
    amount: Decimal
    currency: str = "INR"
    effective_from: date
    effective_to: date | None


class SalaryStructureOut(BaseModel):
    employee_id: str
    as_of: date
    monthly_fixed_gross: Decimal
    components: list[SalaryComponentAmount]


class SalaryRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    revision_id: str
    employee_id: str
    effective_date: date
    previous_gross: Decimal | None
    new_gross: Decimal
    percent_change: Decimal | None
    reason: str
    notes: str | None


class SalaryRevisionCreate(BaseModel):
    effective_date: date
    monthly_fixed_gross: Decimal = Field(..., gt=0)
    reason: str = Field(..., min_length=1, max_length=80)
    notes: str | None = None
    approved_by: str | None = None


class ShiftCreate(BaseModel):
    shift_id: str = Field(min_length=1, max_length=20)
    shift_name: str = Field(min_length=1, max_length=80)
    start_time: time
    end_time: time
    break_minutes: int = Field(default=60, ge=0, le=720)
    expected_work_minutes: int = Field(default=480, gt=0, le=1440)


class ShiftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    shift_id: str
    shift_name: str
    start_time: time
    end_time: time
    break_minutes: int
    expected_work_minutes: int
    is_active: bool


AttendanceStatus = Literal[
    "PRESENT", "ABSENT", "HALF_DAY", "HOLIDAY", "WEEKLY_OFF", "LEAVE", "WFH", "REMOTE"
]


class AttendanceCreate(BaseModel):
    attendance_date: date
    shift_id: str | None = None
    status: AttendanceStatus
    clock_in_at: datetime | None = None
    clock_out_at: datetime | None = None
    worked_minutes: int = Field(default=0, ge=0, le=1440)
    notes: str | None = Field(None, max_length=500)


class AttendanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attendance_id: str
    employee_id: str
    attendance_date: date
    shift_id: str | None
    status: AttendanceStatus
    clock_in_at: datetime | None
    clock_out_at: datetime | None
    worked_minutes: int
    notes: str | None


class LeaveTypeCreate(BaseModel):
    leave_type_id: str = Field(min_length=1, max_length=20)
    code: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=1, max_length=80)
    annual_quota: Decimal = Field(ge=0, max_digits=6, decimal_places=2)
    carry_forward_limit: Decimal = Field(default=Decimal("0"), ge=0, max_digits=6, decimal_places=2)
    is_paid: bool = True


class LeaveTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    leave_type_id: str
    code: str
    name: str
    annual_quota: Decimal
    carry_forward_limit: Decimal
    is_paid: bool
    is_active: bool


class LeaveRequestCreate(BaseModel):
    leave_type_id: str
    start_date: date
    end_date: date
    half_day: bool = False
    half_day_period: Literal["AM", "PM"] | None = None
    reason: str = Field(min_length=1, max_length=500)


class LeaveRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    request_id: str
    employee_id: str
    leave_type_id: str
    start_date: date
    end_date: date
    requested_days: Decimal
    half_day: bool
    half_day_period: Literal["AM", "PM"] | None
    reason: str
    status: Literal["PENDING", "APPROVED", "REJECTED", "CANCELLED"]
    decided_by: str | None
    decision_note: str | None
    decided_at: datetime | None
    created_at: datetime


class LeaveDecision(BaseModel):
    status: Literal["APPROVED", "REJECTED"]
    decided_by: str
    decision_note: str | None = Field(None, max_length=500)


class LeaveBalanceOut(BaseModel):
    employee_id: str
    leave_type_id: str
    leave_code: str
    leave_name: str
    year: int
    annual_quota: Decimal
    carry_forward_days: Decimal
    approved_days: Decimal
    pending_days: Decimal
    available_days: Decimal


class MonthlyAttendanceSummary(BaseModel):
    employee_id: str
    year: int
    month: int
    working_days: Decimal
    days_present: Decimal
    work_from_home_days: Decimal
    absent_days: Decimal
    leave_days: Decimal
    late_days: int
    overtime_hours: Decimal
    missing_checkout_days: int


InvoiceStatus = Literal["DRAFT", "SENT", "PART_PAID", "PAID", "OVERDUE", "CANCELLED"]


class ClientCreate(BaseModel):
    client_id: str | None = Field(None, min_length=1, max_length=20)
    client_name: str = Field(min_length=1, max_length=200)
    industry: str | None = Field(None, max_length=100)
    city: str | None = Field(None, max_length=80)
    state_or_region: str | None = Field(None, max_length=100)
    country: str = Field(default="IN", min_length=2, max_length=2)
    client_type: Literal["DOMESTIC", "INTERNATIONAL"] = "DOMESTIC"
    gst_registration: str | None = Field(None, max_length=30)
    payment_terms_days: int = Field(default=30, ge=0, le=365)
    payment_behaviour: str | None = Field(None, max_length=30)
    primary_service_line: str = Field(default="4001", min_length=4, max_length=10)
    contact_email: EmailStr | None = None
    onboarded_on: date | None = None
    is_active: bool = True


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    client_id: str
    client_name: str
    industry: str | None
    city: str | None
    state_or_region: str | None
    country: str
    client_type: str
    gst_registration: str | None
    payment_terms_days: int
    payment_behaviour: str | None
    primary_service_line: str
    contact_email: str | None
    onboarded_on: date | None
    is_active: bool


class InvoiceItemCreate(BaseModel):
    description: str = Field(min_length=1, max_length=300)
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    unit_price: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    revenue_account: str | None = Field(None, min_length=4, max_length=10)


class InvoiceItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    invoice_item_id: str
    line_no: int
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal
    revenue_account: str


class InvoicePaymentCreate(BaseModel):
    payment_date: date
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    payment_mode: Literal["BANK_TRANSFER", "NEFT", "RTGS", "UPI", "CHEQUE", "CASH", "OTHER"]
    reference_no: str | None = Field(None, max_length=100)
    received_by: str = Field(default="LEDGERFORGE", min_length=1, max_length=36)


class InvoicePaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    payment_id: str
    invoice_id: str
    payment_date: date
    amount: Decimal
    payment_mode: str
    reference_no: str | None
    received_by: str
    ledger_entry_id: str | None


class InvoiceCreate(BaseModel):
    client_id: str
    invoice_date: date
    due_date: date | None = None
    gst_rate_percent: Decimal | None = Field(default=None, ge=0, le=100, max_digits=5, decimal_places=2)
    po_number: str | None = Field(None, max_length=80)
    items: list[InvoiceItemCreate] = Field(min_length=1)


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    invoice_id: str
    invoice_number: str
    client_id: str
    invoice_date: date
    due_date: date
    service_line_account: str
    currency: str
    subtotal: Decimal
    gst_rate_percent: Decimal
    gst_amount: Decimal
    total_amount: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    status: InvoiceStatus
    last_payment_date: date | None
    po_number: str | None
    carried_in_from_prior_period: bool
    ledger_entry_id: str | None
    cancellation_entry_id: str | None
    items: list[InvoiceItemOut]
    payments: list[InvoicePaymentOut]


class ReceivableClientOut(BaseModel):
    client_id: str
    client_name: str
    open_invoice_count: int
    balance_due: Decimal
    oldest_due_date: date | None


class VendorCreate(BaseModel):
    vendor_id: str = Field(min_length=1, max_length=20)
    vendor_name: str = Field(min_length=1, max_length=200)
    primary_expense_account: str = Field(min_length=4, max_length=10)
    payment_terms_days: int = Field(default=30, ge=0, le=365)
    city: str | None = Field(None, max_length=80)
    gst_registration: str | None = Field(None, max_length=30)
    is_active: bool = True


class VendorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vendor_id: str
    vendor_name: str
    primary_expense_account: str
    payment_terms_days: int
    city: str | None
    gst_registration: str | None
    is_active: bool


ExpenseStatus = Literal["SUBMITTED", "APPROVED", "PAID"]


class ExpenseCreate(BaseModel):
    expense_date: date
    vendor_id: str
    bill_reference: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=300)
    department_id: str | None = None
    category_account: str | None = Field(None, min_length=4, max_length=10)
    amount_excl_gst: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    gst_rate_percent: Decimal = Field(default=Decimal("0"), ge=0, le=100, max_digits=5, decimal_places=2)
    due_date: date | None = None
    submitted_by: str = Field(min_length=1, max_length=36)


class ExpenseApprove(BaseModel):
    approved_by: str = Field(min_length=1, max_length=36)


class ExpensePayment(BaseModel):
    paid_date: date
    payment_mode: Literal["BANK_TRANSFER", "NEFT", "RTGS", "UPI", "CHEQUE", "CASH", "OTHER"]


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    expense_id: str
    expense_date: date
    category_account: str
    vendor_id: str
    bill_reference: str
    description: str
    department_id: str | None
    amount_excl_gst: Decimal
    gst_rate_percent: Decimal
    gst_amount: Decimal
    total_amount: Decimal
    due_date: date
    paid_date: date | None
    status: ExpenseStatus
    payment_mode: str | None
    submitted_by: str
    approved_by: str | None
    ledger_entry_id: str | None
    payment_ledger_entry_id: str | None


class VendorSpendOut(BaseModel):
    month: str
    vendor_id: str
    vendor_name: str
    amount_excl_gst: Decimal
    gst_amount: Decimal
    total_amount: Decimal


class MonthlySpendComparisonOut(BaseModel):
    month: str
    csv_total: Decimal
    ledgerforge_total: Decimal
    difference: Decimal
    matches: bool


PayrollRunStatus = Literal["DRAFT", "PROCESSED", "APPROVED", "PAID", "REVERSED"]


class PayrollRunCreate(BaseModel):
    period_start: date
    period_end: date
    pay_date: date | None = None
    run_by: str = Field(min_length=1, max_length=36)
    idempotency_key: str | None = Field(None, min_length=1, max_length=120)


class PayrollRunApprove(BaseModel):
    approved_by: str = Field(min_length=1, max_length=36)


class PayrollRunPay(BaseModel):
    paid_at: date | None = None


class PayrollRunReverse(BaseModel):
    reversal_date: date
    reason: str = Field(min_length=1, max_length=300)


class PayrollRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    run_id: str
    period_start: date
    period_end: date
    pay_date: date | None
    status: PayrollRunStatus
    run_by: str
    approved_by: str | None
    employees_paid: int
    total_gross: Decimal
    total_deductions: Decimal
    total_net: Decimal
    total_employer_contributions: Decimal
    total_employer_cost: Decimal
    idempotency_key: str
    calculation_version: str
    journal_entry_id: str | None
    payment_entry_id: str | None
    reversal_entry_id: str | None
    payment_reversal_entry_id: str | None
    created_at: datetime
    processed_at: datetime | None
    approved_at: datetime | None
    paid_at: datetime | None


class PayslipOut(BaseModel):
    run_id: str
    employee_id: str
    employee_name: str
    period_start: date
    period_end: date
    earnings: dict[str, Decimal]
    deductions: dict[str, Decimal]
    gross_pay: Decimal
    total_deductions: Decimal
    net_pay: Decimal
