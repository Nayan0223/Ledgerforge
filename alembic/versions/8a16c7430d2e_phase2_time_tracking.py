from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8a16c7430d2e"
down_revision: Union[str, Sequence[str], None] = "dfdf63f603f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "shifts",
        sa.Column("shift_id", sa.String(length=20), primary_key=True),
        sa.Column("shift_name", sa.String(length=80), nullable=False, unique=True),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("break_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("expected_work_minutes", sa.Integer(), nullable=False, server_default="480"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("break_minutes >= 0", name="ck_shifts_break_minutes_nonnegative"),
        sa.CheckConstraint("expected_work_minutes > 0", name="ck_shifts_expected_minutes_positive"),
    )
    op.create_table(
        "attendance_records",
        sa.Column("attendance_id", sa.String(length=36), primary_key=True),
        sa.Column("employee_id", sa.String(length=16), sa.ForeignKey("employees.employee_id"), nullable=False),
        sa.Column("attendance_date", sa.Date(), nullable=False),
        sa.Column("shift_id", sa.String(length=20), sa.ForeignKey("shifts.shift_id"), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("clock_in_at", sa.DateTime(), nullable=True),
        sa.Column("clock_out_at", sa.DateTime(), nullable=True),
        sa.Column("worked_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("employee_id", "attendance_date", name="uq_attendance_employee_date"),
        sa.CheckConstraint(
            "status IN ('PRESENT', 'ABSENT', 'HALF_DAY', 'HOLIDAY', 'WEEKLY_OFF', 'LEAVE', 'WFH', 'REMOTE')",
            name="ck_attendance_status",
        ),
        sa.CheckConstraint("worked_minutes >= 0", name="ck_attendance_worked_minutes_nonnegative"),
    )
    op.create_table(
        "leave_types",
        sa.Column("leave_type_id", sa.String(length=20), primary_key=True),
        sa.Column("code", sa.String(length=20), nullable=False, unique=True),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("annual_quota", sa.Numeric(precision=6, scale=2), nullable=False, server_default="0"),
        sa.Column("carry_forward_limit", sa.Numeric(precision=6, scale=2), nullable=False, server_default="0"),
        sa.Column("is_paid", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("annual_quota >= 0", name="ck_leave_types_quota_nonnegative"),
        sa.CheckConstraint("carry_forward_limit >= 0", name="ck_leave_types_carry_nonnegative"),
    )
    op.create_table(
        "leave_requests",
        sa.Column("request_id", sa.String(length=36), primary_key=True),
        sa.Column("employee_id", sa.String(length=16), sa.ForeignKey("employees.employee_id"), nullable=False),
        sa.Column("leave_type_id", sa.String(length=20), sa.ForeignKey("leave_types.leave_type_id"), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("requested_days", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("half_day", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("half_day_period", sa.String(length=2), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="PENDING"),
        sa.Column("decided_by", sa.String(length=16), sa.ForeignKey("employees.employee_id"), nullable=True),
        sa.Column("decision_note", sa.String(length=500), nullable=True),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("end_date >= start_date", name="ck_leave_requests_date_order"),
        sa.CheckConstraint("requested_days > 0", name="ck_leave_requests_days_positive"),
        sa.CheckConstraint("status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')", name="ck_leave_requests_status"),
    )
    op.create_index("ix_leave_requests_employee_dates", "leave_requests", ["employee_id", "start_date", "end_date"])
    op.create_table(
        "leave_balances",
        sa.Column("balance_id", sa.String(length=36), primary_key=True),
        sa.Column("employee_id", sa.String(length=16), sa.ForeignKey("employees.employee_id"), nullable=False),
        sa.Column("leave_type_id", sa.String(length=20), sa.ForeignKey("leave_types.leave_type_id"), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("entitled_days", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("used_days", sa.Numeric(precision=6, scale=2), nullable=False, server_default="0"),
        sa.UniqueConstraint("employee_id", "leave_type_id", "year", name="uq_leave_balance_employee_type_year"),
        sa.CheckConstraint("year >= 2000", name="ck_leave_balance_year"),
        sa.CheckConstraint("entitled_days >= 0", name="ck_leave_balance_entitled_nonnegative"),
        sa.CheckConstraint("used_days >= 0", name="ck_leave_balance_used_nonnegative"),
        sa.CheckConstraint("used_days <= entitled_days", name="ck_leave_balance_used_lte_entitled"),
    )
    op.create_table(
        "holidays",
        sa.Column("holiday_id", sa.String(length=36), primary_key=True),
        sa.Column("holiday_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("state", sa.String(length=80), nullable=True),
        sa.UniqueConstraint("holiday_date", "name", "state", name="uq_holidays_date_name_state"),
    )
    op.create_index("ix_holidays_date_state", "holidays", ["holiday_date", "state"])


def downgrade() -> None:
    op.drop_index("ix_holidays_date_state", table_name="holidays")
    op.drop_table("holidays")
    op.drop_table("leave_balances")
    op.drop_index("ix_leave_requests_employee_dates", table_name="leave_requests")
    op.drop_table("leave_requests")
    op.drop_table("leave_types")
    op.drop_table("attendance_records")
    op.drop_table("shifts")
