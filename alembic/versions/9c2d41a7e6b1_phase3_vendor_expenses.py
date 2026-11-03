from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9c2d41a7e6b1"
down_revision: Union[str, Sequence[str], None] = "5a9f2b71c4d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "vendors",
        sa.Column("vendor_id", sa.String(length=20), primary_key=True),
        sa.Column("vendor_name", sa.String(length=200), nullable=False),
        sa.Column("primary_expense_account", sa.String(length=10), nullable=False),
        sa.Column("payment_terms_days", sa.Integer(), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=True),
        sa.Column("gst_registration", sa.String(length=30), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("payment_terms_days >= 0", name="ck_vendors_payment_terms_nonnegative"),
        sa.CheckConstraint("is_active IN (0, 1)", name="ck_vendors_active_boolean"),
    )
    op.create_table(
        "expenses",
        sa.Column("expense_id", sa.String(length=36), primary_key=True),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("category_account", sa.String(length=10), nullable=False),
        sa.Column("vendor_id", sa.String(length=20), sa.ForeignKey("vendors.vendor_id"), nullable=False),
        sa.Column("bill_reference", sa.String(length=80), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=False),
        sa.Column("department_id", sa.String(length=10), sa.ForeignKey("departments.department_id"), nullable=True),
        sa.Column("amount_excl_gst", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("gst_rate_percent", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("gst_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("paid_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("payment_mode", sa.String(length=30), nullable=True),
        sa.Column("submitted_by", sa.String(length=36), nullable=False),
        sa.Column("approved_by", sa.String(length=36), nullable=True),
        sa.Column("ledger_entry_id", sa.String(length=36), nullable=True),
        sa.Column("payment_ledger_entry_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("vendor_id", "bill_reference", name="uq_expenses_vendor_bill_reference"),
        sa.CheckConstraint("status IN ('SUBMITTED', 'APPROVED', 'PAID')", name="ck_expenses_status"),
        sa.CheckConstraint("amount_excl_gst > 0 AND gst_amount >= 0 AND total_amount > 0", name="ck_expenses_amounts_positive"),
        sa.CheckConstraint("gst_rate_percent >= 0", name="ck_expenses_gst_rate_nonnegative"),
    )
    op.create_index("ix_expenses_vendor_date", "expenses", ["vendor_id", "expense_date"])
    op.create_index("ix_expenses_status_due", "expenses", ["status", "due_date"])


def downgrade() -> None:
    op.drop_index("ix_expenses_status_due", table_name="expenses")
    op.drop_index("ix_expenses_vendor_date", table_name="expenses")
    op.drop_table("expenses")
    op.drop_table("vendors")
