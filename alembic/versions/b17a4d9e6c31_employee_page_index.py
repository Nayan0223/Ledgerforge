"""Index employee department/status pagination queries."""

from alembic import op


revision = "b17a4d9e6c31"
down_revision = "4fb2a65c18d7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_employees_department_active_employee",
        "employees",
        ["department_id", "is_active", "employee_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_employees_department_active_employee", table_name="employees")
