"""Track the latest mutation time for incremental payroll exports."""

from alembic import op
import sqlalchemy as sa


revision = "c46a102e9b8d"
down_revision = "b17a4d9e6c31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("payroll_runs") as batch:
        batch.add_column(
            sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False)
        )
        batch.create_index("ix_payroll_runs_updated_at", ["updated_at"])


def downgrade() -> None:
    with op.batch_alter_table("payroll_runs") as batch:
        batch.drop_index("ix_payroll_runs_updated_at")
        batch.drop_column("updated_at")
