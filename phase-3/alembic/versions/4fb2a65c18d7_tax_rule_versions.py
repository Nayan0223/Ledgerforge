"""Create effective-dated tax configuration tables.

Revision ID: 4fb2a65c18d7
Revises: 3d8f7c2a91b4
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4fb2a65c18d7"
down_revision: Union[str, Sequence[str], None] = "3d8f7c2a91b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tax_slabs",
        sa.Column("slab_id", sa.String(length=30), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("regime", sa.String(length=20), nullable=False),
        sa.Column("financial_year", sa.String(length=12), nullable=False),
        sa.Column("income_from", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("income_to", sa.Numeric(precision=14, scale=2), nullable=True),
        sa.Column("rate_percent", sa.Numeric(precision=7, scale=4), nullable=False),
        sa.Column("note", sa.String(length=300), nullable=True),
        sa.PrimaryKeyConstraint("slab_id", "effective_from"),
        sa.CheckConstraint("income_from >= 0", name="ck_tax_slabs_income_from_nonnegative"),
        sa.CheckConstraint("income_to IS NULL OR income_to > income_from", name="ck_tax_slabs_income_bounds"),
        sa.CheckConstraint("rate_percent >= 0 AND rate_percent <= 100", name="ck_tax_slabs_rate_range"),
    )
    op.create_index("ix_tax_slabs_lookup", "tax_slabs", ["financial_year", "regime", "effective_from"])

    op.create_table(
        "tax_parameters",
        sa.Column("parameter", sa.String(length=60), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("value", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("note", sa.String(length=300), nullable=True),
        sa.PrimaryKeyConstraint("parameter", "effective_from"),
    )
    op.create_index("ix_tax_parameters_effective", "tax_parameters", ["parameter", "effective_from"])

    op.create_table(
        "statutory_rates",
        sa.Column("parameter", sa.String(length=60), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("value", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column("unit", sa.String(length=40), nullable=False),
        sa.Column("note", sa.String(length=300), nullable=True),
        sa.PrimaryKeyConstraint("parameter", "effective_from"),
    )
    op.create_index("ix_statutory_rates_effective", "statutory_rates", ["parameter", "effective_from"])


def downgrade() -> None:
    op.drop_index("ix_statutory_rates_effective", table_name="statutory_rates")
    op.drop_table("statutory_rates")
    op.drop_index("ix_tax_parameters_effective", table_name="tax_parameters")
    op.drop_table("tax_parameters")
    op.drop_index("ix_tax_slabs_lookup", table_name="tax_slabs")
    op.drop_table("tax_slabs")
