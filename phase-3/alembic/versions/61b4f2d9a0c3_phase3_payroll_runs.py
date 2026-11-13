from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "61b4f2d9a0c3"
down_revision: Union[str, Sequence[str], None] = "9c2d41a7e6b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "payroll_runs",
        sa.Column("run_id", sa.String(length=30), primary_key=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("pay_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("run_by", sa.String(length=36), nullable=False),
        sa.Column("approved_by", sa.String(length=36), nullable=True),
        sa.Column("employees_paid", sa.Integer(), nullable=False),
        sa.Column("total_gross", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("total_deductions", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("total_net", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("total_employer_contributions", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("total_employer_cost", sa.Numeric(precision=16, scale=2), nullable=False),
        sa.Column("idempotency_key", sa.String(length=120), nullable=False, unique=True),
        sa.Column("calculation_version", sa.String(length=40), nullable=False),
        sa.Column("journal_entry_id", sa.String(length=36), nullable=True),
        sa.Column("payment_entry_id", sa.String(length=36), nullable=True),
        sa.Column("reversal_entry_id", sa.String(length=36), nullable=True),
        sa.Column("payment_reversal_entry_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("period_start", "period_end", name="uq_payroll_runs_period"),
        sa.CheckConstraint("period_end >= period_start", name="ck_payroll_runs_period_order"),
        sa.CheckConstraint("status IN ('DRAFT', 'PROCESSED', 'APPROVED', 'PAID', 'REVERSED')", name="ck_payroll_runs_status"),
        sa.CheckConstraint("employees_paid >= 0", name="ck_payroll_runs_employee_count_nonnegative"),
    )
    op.create_index("ix_payroll_runs_status_period", "payroll_runs", ["status", "period_end"])
    op.create_table(
        "payroll_run_items",
        sa.Column("payroll_item_id", sa.String(length=36), primary_key=True),
        sa.Column("run_id", sa.String(length=30), sa.ForeignKey("payroll_runs.run_id", ondelete="CASCADE"), nullable=False),
        sa.Column("employee_id", sa.String(length=16), nullable=False),
        sa.Column("department_id", sa.String(length=10), nullable=False),
        sa.Column("monthly_fixed_gross", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("earned_fixed_pay", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("basic", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("overtime_pay", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("variable_pay", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("gross_pay", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("pf_employee", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("esi_employee", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("professional_tax", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("tds", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("other_deductions", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total_deductions", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("net_pay", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("pf_employer", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("esi_employer", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.UniqueConstraint("run_id", "employee_id", name="uq_payroll_run_items_employee"),
        sa.CheckConstraint("gross_pay >= 0 AND total_deductions >= 0 AND net_pay >= 0", name="ck_payroll_run_items_pay_nonnegative"),
    )
    op.create_index("ix_payroll_run_items_employee", "payroll_run_items", ["employee_id"])


def downgrade() -> None:
    op.drop_index("ix_payroll_run_items_employee", table_name="payroll_run_items")
    op.drop_table("payroll_run_items")
    op.drop_index("ix_payroll_runs_status_period", table_name="payroll_runs")
    op.drop_table("payroll_runs")
