from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, Text, Time, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Department(Base):
    __tablename__ = "departments"

    department_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    department_name: Mapped[str] = mapped_column(String(100), nullable=False)
    cost_center: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(String(300), nullable=True)

    employees: Mapped[list["Employee"]] = relationship(back_populates="department")


class Role(Base):
    __tablename__ = "roles"

    role_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    role_title: Mapped[str] = mapped_column(String(120), nullable=False)
    job_family: Mapped[str] = mapped_column(String(80), nullable=False)
    level: Mapped[int] = mapped_column(nullable=False)
    overtime_eligible: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    min_annual_ctc: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    max_annual_ctc: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_billable: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    grade: Mapped[str] = mapped_column(String(20), nullable=False)


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    username: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.employee_id"), unique=True)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)


class TaxSlab(Base):
    __tablename__ = "tax_slabs"
    __table_args__ = (
        CheckConstraint("income_from >= 0", name="ck_tax_slabs_income_from_nonnegative"),
        CheckConstraint("income_to IS NULL OR income_to > income_from", name="ck_tax_slabs_income_bounds"),
        CheckConstraint("rate_percent >= 0 AND rate_percent <= 100", name="ck_tax_slabs_rate_range"),
        Index("ix_tax_slabs_lookup", "financial_year", "regime", "effective_from"),
    )

    slab_id: Mapped[str] = mapped_column(String(30), primary_key=True)
    effective_from: Mapped[date] = mapped_column(Date, primary_key=True)
    regime: Mapped[str] = mapped_column(String(20), nullable=False)
    financial_year: Mapped[str] = mapped_column(String(12), nullable=False)
    income_from: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    income_to: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    rate_percent: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)


class TaxParameter(Base):
    __tablename__ = "tax_parameters"
    __table_args__ = (Index("ix_tax_parameters_effective", "parameter", "effective_from"),)

    parameter: Mapped[str] = mapped_column(String(60), primary_key=True)
    effective_from: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)


class StatutoryRate(Base):
    __tablename__ = "statutory_rates"
    __table_args__ = (Index("ix_statutory_rates_effective", "parameter", "effective_from"),)

    parameter: Mapped[str] = mapped_column(String(60), primary_key=True)
    effective_from: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = (
        Index("ix_employees_department_id", "department_id"),
        Index("ix_employees_department_active_employee", "department_id", "is_active", "employee_id"),
        Index("ix_employees_manager_id", "manager_id"),
        Index("ix_employees_full_name", "full_name"),
        Index("ix_employees_employment_status", "employment_status"),
        Index("ix_employees_role_id", "role_id"),
    )

    employee_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    work_email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    personal_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    department_id: Mapped[str] = mapped_column(
        ForeignKey("departments.department_id"), nullable=False
    )
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.role_id"), nullable=False)
    manager_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=True
    )
    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    employment_status: Mapped[str] = mapped_column(String(20), nullable=False)
    employment_type: Mapped[str] = mapped_column(String(20), nullable=False, default="PERMANENT")
    work_location: Mapped[str] = mapped_column(String(80), nullable=False)
    work_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    state: Mapped[str] = mapped_column(String(80), nullable=False)
    pf_applicable: Mapped[str] = mapped_column(String(1), nullable=False, default="Y")
    esi_applicable: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    overtime_eligible: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    department: Mapped["Department"] = relationship(back_populates="employees")
    role: Mapped["Role"] = relationship()
    manager: Mapped["Employee | None"] = relationship(
        back_populates="reports", remote_side="Employee.employee_id"
    )
    reports: Mapped[list["Employee"]] = relationship(back_populates="manager")
    assignments: Mapped[list["EmployeeAssignment"]] = relationship(
        back_populates="employee", foreign_keys="[EmployeeAssignment.employee_id]"
    )
    salary_structures: Mapped[list["SalaryStructure"]] = relationship(
        back_populates="employee"
    )
    salary_revisions: Mapped[list["SalaryRevision"]] = relationship(
        back_populates="employee"
    )


class EmployeeAssignment(Base):
    __tablename__ = "employee_assignments"
    __table_args__ = (
        Index("ix_assignments_employee_id", "employee_id"),
        Index("ix_assignments_department_id", "department_id"),
        Index("ix_assignments_dates", "employee_id", "effective_from"),
    )

    assignment_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    employee_id: Mapped[str] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=False
    )
    department_id: Mapped[str] = mapped_column(
        ForeignKey("departments.department_id"), nullable=False
    )
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.role_id"), nullable=False)
    manager_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=True
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    reason: Mapped[str] = mapped_column(String(80), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)

    employee: Mapped["Employee"] = relationship(
        back_populates="assignments", foreign_keys=[employee_id]
    )


class Shift(Base):
    __tablename__ = "shifts"
    __table_args__ = (
        CheckConstraint("break_minutes >= 0", name="ck_shifts_break_minutes_nonnegative"),
        CheckConstraint("expected_work_minutes > 0", name="ck_shifts_expected_minutes_positive"),
    )

    shift_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    shift_name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    break_minutes: Mapped[int] = mapped_column(nullable=False, default=60)
    expected_work_minutes: Mapped[int] = mapped_column(nullable=False, default=480)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_employee_date"),
        CheckConstraint(
            "status IN ('PRESENT', 'ABSENT', 'HALF_DAY', 'HOLIDAY', 'WEEKLY_OFF', 'LEAVE', 'WFH', 'REMOTE')",
            name="ck_attendance_status",
        ),
        CheckConstraint("worked_minutes >= 0", name="ck_attendance_worked_minutes_nonnegative"),
    )

    attendance_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.employee_id"), nullable=False)
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    shift_id: Mapped[str | None] = mapped_column(ForeignKey("shifts.shift_id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    clock_in_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    clock_out_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    worked_minutes: Mapped[int] = mapped_column(nullable=False, default=0)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    employee: Mapped["Employee"] = relationship()
    shift: Mapped["Shift | None"] = relationship()


class LeaveType(Base):
    __tablename__ = "leave_types"
    __table_args__ = (
        CheckConstraint("annual_quota >= 0", name="ck_leave_types_quota_nonnegative"),
        CheckConstraint("carry_forward_limit >= 0", name="ck_leave_types_carry_nonnegative"),
    )

    leave_type_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    annual_quota: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("0"))
    carry_forward_limit: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("0"))
    is_paid: Mapped[bool] = mapped_column(nullable=False, default=True)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)


class LeaveRequest(Base):
    __tablename__ = "leave_requests"
    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="ck_leave_requests_date_order"),
        CheckConstraint("requested_days > 0", name="ck_leave_requests_days_positive"),
        CheckConstraint("status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')", name="ck_leave_requests_status"),
        Index("ix_leave_requests_employee_dates", "employee_id", "start_date", "end_date"),
    )

    request_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.employee_id"), nullable=False)
    leave_type_id: Mapped[str] = mapped_column(ForeignKey("leave_types.leave_type_id"), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    requested_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    half_day: Mapped[bool] = mapped_column(nullable=False, default=False)
    half_day_period: Mapped[str | None] = mapped_column(String(2), nullable=True)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("employees.employee_id"), nullable=True)
    decision_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    employee: Mapped["Employee"] = relationship(foreign_keys=[employee_id])
    leave_type: Mapped["LeaveType"] = relationship()
    approver: Mapped["Employee | None"] = relationship(foreign_keys=[decided_by])


class LeaveBalance(Base):
    __tablename__ = "leave_balances"
    __table_args__ = (
        UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_leave_balance_employee_type_year"),
        CheckConstraint("year >= 2000", name="ck_leave_balance_year"),
        CheckConstraint("entitled_days >= 0", name="ck_leave_balance_entitled_nonnegative"),
        CheckConstraint("used_days >= 0", name="ck_leave_balance_used_nonnegative"),
        CheckConstraint("used_days <= entitled_days", name="ck_leave_balance_used_lte_entitled"),
    )

    balance_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.employee_id"), nullable=False)
    leave_type_id: Mapped[str] = mapped_column(ForeignKey("leave_types.leave_type_id"), nullable=False)
    year: Mapped[int] = mapped_column(nullable=False)
    entitled_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    used_days: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("0"))

    employee: Mapped["Employee"] = relationship()
    leave_type: Mapped["LeaveType"] = relationship()


class Holiday(Base):
    __tablename__ = "holidays"
    __table_args__ = (
        UniqueConstraint("holiday_date", "name", "state", name="uq_holidays_date_name_state"),
        Index("ix_holidays_date_state", "holiday_date", "state"),
    )

    holiday_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    state: Mapped[str | None] = mapped_column(String(80), nullable=True)


class SalaryComponent(Base):
    __tablename__ = "salary_components"

    component_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    component_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    component_name: Mapped[str] = mapped_column(String(100), nullable=False)
    component_type: Mapped[str] = mapped_column(String(20), nullable=False)
    is_taxable: Mapped[str] = mapped_column(String(1), nullable=False, default="Y")
    display_order: Mapped[int] = mapped_column(nullable=False)


class SalaryRevision(Base):
    __tablename__ = "salary_revisions"
    __table_args__ = (Index("ix_revisions_employee_id", "employee_id"),)

    revision_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    employee_id: Mapped[str] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=False
    )
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    previous_gross: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    new_gross: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    percent_change: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    reason: Mapped[str] = mapped_column(String(80), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(16), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    employee: Mapped["Employee"] = relationship(back_populates="salary_revisions")
    structures: Mapped[list["SalaryStructure"]] = relationship(
        back_populates="revision"
    )


class SalaryStructure(Base):
    __tablename__ = "salary_structures"
    __table_args__ = (
        Index("ix_structures_employee_dates", "employee_id", "effective_from"),
        Index("ix_structures_component_id", "component_id"),
    )

    structure_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    employee_id: Mapped[str] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=False
    )
    component_id: Mapped[str] = mapped_column(
        ForeignKey("salary_components.component_id"), nullable=False
    )
    revision_id: Mapped[str] = mapped_column(
        ForeignKey("salary_revisions.revision_id"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    employee: Mapped["Employee"] = relationship(back_populates="salary_structures")
    component: Mapped["SalaryComponent"] = relationship()
    revision: Mapped["SalaryRevision"] = relationship(back_populates="structures")


class Client(Base):
    __tablename__ = "clients"
    __table_args__ = (
        CheckConstraint("payment_terms_days >= 0", name="ck_clients_payment_terms_nonnegative"),
    )

    client_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    client_name: Mapped[str] = mapped_column(String(200), nullable=False)
    industry: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    state_or_region: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(String(2), nullable=False, default="IN")
    client_type: Mapped[str] = mapped_column(String(20), nullable=False, default="DOMESTIC")
    gst_registration: Mapped[str | None] = mapped_column(String(30), nullable=True)
    payment_terms_days: Mapped[int] = mapped_column(nullable=False, default=30)
    payment_behaviour: Mapped[str | None] = mapped_column(String(30), nullable=True)
    primary_service_line: Mapped[str] = mapped_column(String(10), nullable=False, default="4001")
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    onboarded_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)

    invoices: Mapped[list["Invoice"]] = relationship(back_populates="client")


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = (
        CheckConstraint("due_date >= invoice_date", name="ck_invoices_due_after_issue"),
        CheckConstraint("subtotal >= 0 AND gst_amount >= 0 AND total_amount >= 0", name="ck_invoices_amounts_nonnegative"),
        CheckConstraint("amount_paid >= 0 AND balance_due >= 0", name="ck_invoices_balances_nonnegative"),
        CheckConstraint("amount_paid + balance_due = total_amount OR (status IN ('DRAFT', 'CANCELLED') AND amount_paid = 0 AND balance_due = 0)", name="ck_invoices_paid_plus_due"),
        CheckConstraint("status IN ('DRAFT', 'SENT', 'PART_PAID', 'PAID', 'OVERDUE', 'CANCELLED')", name="ck_invoices_status"),
        Index("ix_invoices_client_status", "client_id", "status"),
        Index("ix_invoices_due_status", "due_date", "status"),
    )

    invoice_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    invoice_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    client_id: Mapped[str] = mapped_column(ForeignKey("clients.client_id"), nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    service_line_account: Mapped[str] = mapped_column(String(10), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_rate_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0"))
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    balance_due: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    last_payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    po_number: Mapped[str | None] = mapped_column(String(80), nullable=True)
    carried_in_from_prior_period: Mapped[bool] = mapped_column(nullable=False, default=False)
    created_by: Mapped[str] = mapped_column(String(36), nullable=False, default="LEDGERFORGE")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    ledger_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    cancellation_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    client: Mapped["Client"] = relationship(back_populates="invoices")
    items: Mapped[list["InvoiceItem"]] = relationship(back_populates="invoice", cascade="all, delete-orphan", order_by="InvoiceItem.line_no")
    payments: Mapped[list["InvoicePayment"]] = relationship(back_populates="invoice", cascade="all, delete-orphan", order_by="InvoicePayment.payment_date")


class InvoiceItem(Base):
    __tablename__ = "invoice_items"
    __table_args__ = (
        UniqueConstraint("invoice_id", "line_no", name="uq_invoice_items_invoice_line"),
        CheckConstraint("quantity > 0", name="ck_invoice_items_quantity_positive"),
        CheckConstraint("unit_price >= 0 AND amount >= 0", name="ck_invoice_items_amounts_nonnegative"),
    )

    invoice_item_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.invoice_id", ondelete="CASCADE"), nullable=False)
    line_no: Mapped[int] = mapped_column(nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    revenue_account: Mapped[str] = mapped_column(String(10), nullable=False)

    invoice: Mapped["Invoice"] = relationship(back_populates="items")


class InvoicePayment(Base):
    __tablename__ = "invoice_payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_invoice_payments_amount_positive"),
        Index("ix_invoice_payments_invoice_date", "invoice_id", "payment_date"),
    )

    payment_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.invoice_id"), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_mode: Mapped[str] = mapped_column(String(30), nullable=False)
    reference_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    received_by: Mapped[str] = mapped_column(String(36), nullable=False, default="LEDGERFORGE")
    ledger_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    invoice: Mapped["Invoice"] = relationship(back_populates="payments")


class Vendor(Base):
    __tablename__ = "vendors"
    __table_args__ = (
        CheckConstraint("payment_terms_days >= 0", name="ck_vendors_payment_terms_nonnegative"),
    )

    vendor_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    vendor_name: Mapped[str] = mapped_column(String(200), nullable=False)
    primary_expense_account: Mapped[str] = mapped_column(String(10), nullable=False)
    payment_terms_days: Mapped[int] = mapped_column(nullable=False, default=30)
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    gst_registration: Mapped[str | None] = mapped_column(String(30), nullable=True)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)

    expenses: Mapped[list["Expense"]] = relationship(back_populates="vendor")


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (
        UniqueConstraint("vendor_id", "bill_reference", name="uq_expenses_vendor_bill_reference"),
        CheckConstraint("status IN ('SUBMITTED', 'APPROVED', 'PAID')", name="ck_expenses_status"),
        CheckConstraint("amount_excl_gst > 0 AND gst_amount >= 0 AND total_amount > 0", name="ck_expenses_amounts_positive"),
        CheckConstraint("gst_rate_percent >= 0", name="ck_expenses_gst_rate_nonnegative"),
        Index("ix_expenses_vendor_date", "vendor_id", "expense_date"),
        Index("ix_expenses_status_due", "status", "due_date"),
    )

    expense_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    category_account: Mapped[str] = mapped_column(String(10), nullable=False)
    vendor_id: Mapped[str] = mapped_column(ForeignKey("vendors.vendor_id"), nullable=False)
    bill_reference: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.department_id"), nullable=True)
    amount_excl_gst: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gst_rate_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0"))
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    paid_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="SUBMITTED")
    payment_mode: Mapped[str | None] = mapped_column(String(30), nullable=True)
    submitted_by: Mapped[str] = mapped_column(String(36), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    ledger_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    payment_ledger_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    vendor: Mapped["Vendor"] = relationship(back_populates="expenses")
    department: Mapped["Department | None"] = relationship()


class PayrollRun(Base):
    __tablename__ = "payroll_runs"
    __table_args__ = (
        UniqueConstraint("period_start", "period_end", name="uq_payroll_runs_period"),
        CheckConstraint("period_end >= period_start", name="ck_payroll_runs_period_order"),
        CheckConstraint("status IN ('DRAFT', 'PROCESSED', 'APPROVED', 'PAID', 'REVERSED')", name="ck_payroll_runs_status"),
        CheckConstraint("employees_paid >= 0", name="ck_payroll_runs_employee_count_nonnegative"),
        Index("ix_payroll_runs_status_period", "status", "period_end"),
        Index("ix_payroll_runs_updated_at", "updated_at"),
    )

    run_id: Mapped[str] = mapped_column(String(30), primary_key=True)
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    pay_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    run_by: Mapped[str] = mapped_column(String(36), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    employees_paid: Mapped[int] = mapped_column(nullable=False, default=0)
    total_gross: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False, default=Decimal("0"))
    total_deductions: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False, default=Decimal("0"))
    total_net: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False, default=Decimal("0"))
    total_employer_contributions: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False, default=Decimal("0"))
    total_employer_cost: Mapped[Decimal] = mapped_column(Numeric(16, 2), nullable=False, default=Decimal("0"))
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    calculation_version: Mapped[str] = mapped_column(String(40), nullable=False, default="payroll-engine-1.0")
    journal_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    payment_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    reversal_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    payment_reversal_entry_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    items: Mapped[list["PayrollRunItem"]] = relationship(
        back_populates="payroll_run", cascade="all, delete-orphan", order_by="PayrollRunItem.employee_id"
    )


class PayrollRunItem(Base):
    __tablename__ = "payroll_run_items"
    __table_args__ = (
        UniqueConstraint("run_id", "employee_id", name="uq_payroll_run_items_employee"),
        CheckConstraint("gross_pay >= 0 AND total_deductions >= 0 AND net_pay >= 0", name="ck_payroll_run_items_pay_nonnegative"),
        Index("ix_payroll_run_items_employee", "employee_id"),
    )

    payroll_item_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("payroll_runs.run_id", ondelete="CASCADE"), nullable=False)
    # Payroll input snapshots use source-system IDs, which can predate the HR master rows.
    employee_id: Mapped[str] = mapped_column(String(16), nullable=False)
    department_id: Mapped[str] = mapped_column(String(10), nullable=False)
    monthly_fixed_gross: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    earned_fixed_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    basic: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    overtime_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    variable_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    gross_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    pf_employee: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    esi_employee: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    professional_tax: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tds: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    other_deductions: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_deductions: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    net_pay: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    pf_employer: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    esi_employer: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    payroll_run: Mapped["PayrollRun"] = relationship(back_populates="items")
