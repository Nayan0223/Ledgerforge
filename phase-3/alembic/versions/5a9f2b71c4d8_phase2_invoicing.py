from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "5a9f2b71c4d8"
down_revision: Union[str, Sequence[str], None] = "8a16c7430d2e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "clients",
        sa.Column("client_id", sa.String(length=20), primary_key=True),
        sa.Column("client_name", sa.String(length=200), nullable=False),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.Column("city", sa.String(length=80), nullable=True),
        sa.Column("state_or_region", sa.String(length=100), nullable=True),
        sa.Column("country", sa.String(length=2), nullable=False),
        sa.Column("client_type", sa.String(length=20), nullable=False),
        sa.Column("gst_registration", sa.String(length=30), nullable=True),
        sa.Column("payment_terms_days", sa.Integer(), nullable=False),
        sa.Column("payment_behaviour", sa.String(length=30), nullable=True),
        sa.Column("primary_service_line", sa.String(length=10), nullable=False),
        sa.Column("contact_email", sa.String(length=255), nullable=True),
        sa.Column("onboarded_on", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("payment_terms_days >= 0", name="ck_clients_payment_terms_nonnegative"),
        sa.CheckConstraint("is_active IN (0, 1)", name="ck_clients_active_boolean"),
    )
    op.create_table(
        "invoices",
        sa.Column("invoice_id", sa.String(length=36), primary_key=True),
        sa.Column("invoice_number", sa.String(length=40), nullable=False, unique=True),
        sa.Column("client_id", sa.String(length=20), sa.ForeignKey("clients.client_id"), nullable=False),
        sa.Column("invoice_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("service_line_account", sa.String(length=10), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("subtotal", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("gst_rate_percent", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("gst_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("balance_due", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("last_payment_date", sa.Date(), nullable=True),
        sa.Column("po_number", sa.String(length=80), nullable=True),
        sa.Column("carried_in_from_prior_period", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("ledger_entry_id", sa.String(length=36), nullable=True),
        sa.Column("cancellation_entry_id", sa.String(length=36), nullable=True),
        sa.CheckConstraint("due_date >= invoice_date", name="ck_invoices_due_after_issue"),
        sa.CheckConstraint("subtotal >= 0 AND gst_amount >= 0 AND total_amount >= 0", name="ck_invoices_amounts_nonnegative"),
        sa.CheckConstraint("amount_paid >= 0 AND balance_due >= 0", name="ck_invoices_balances_nonnegative"),
        sa.CheckConstraint("amount_paid + balance_due = total_amount OR (status IN ('DRAFT', 'CANCELLED') AND amount_paid = 0 AND balance_due = 0)", name="ck_invoices_paid_plus_due"),
        sa.CheckConstraint("status IN ('DRAFT', 'SENT', 'PART_PAID', 'PAID', 'OVERDUE', 'CANCELLED')", name="ck_invoices_status"),
    )
    op.create_index("ix_invoices_client_status", "invoices", ["client_id", "status"])
    op.create_index("ix_invoices_due_status", "invoices", ["due_date", "status"])
    op.create_table(
        "invoice_items",
        sa.Column("invoice_item_id", sa.String(length=36), primary_key=True),
        sa.Column("invoice_id", sa.String(length=36), sa.ForeignKey("invoices.invoice_id", ondelete="CASCADE"), nullable=False),
        sa.Column("line_no", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("revenue_account", sa.String(length=10), nullable=False),
        sa.UniqueConstraint("invoice_id", "line_no", name="uq_invoice_items_invoice_line"),
        sa.CheckConstraint("quantity > 0", name="ck_invoice_items_quantity_positive"),
        sa.CheckConstraint("unit_price >= 0 AND amount >= 0", name="ck_invoice_items_amounts_nonnegative"),
    )
    op.create_table(
        "invoice_payments",
        sa.Column("payment_id", sa.String(length=36), primary_key=True),
        sa.Column("invoice_id", sa.String(length=36), sa.ForeignKey("invoices.invoice_id"), nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("payment_mode", sa.String(length=30), nullable=False),
        sa.Column("reference_no", sa.String(length=100), nullable=True),
        sa.Column("received_by", sa.String(length=36), nullable=False),
        sa.Column("ledger_entry_id", sa.String(length=36), nullable=True),
        sa.CheckConstraint("amount > 0", name="ck_invoice_payments_amount_positive"),
    )
    op.create_index("ix_invoice_payments_invoice_date", "invoice_payments", ["invoice_id", "payment_date"])


def downgrade() -> None:
    op.drop_index("ix_invoice_payments_invoice_date", table_name="invoice_payments")
    op.drop_table("invoice_payments")
    op.drop_table("invoice_items")
    op.drop_index("ix_invoices_due_status", table_name="invoices")
    op.drop_index("ix_invoices_client_status", table_name="invoices")
    op.drop_table("invoices")
    op.drop_table("clients")
