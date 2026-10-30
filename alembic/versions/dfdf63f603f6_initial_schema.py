"""initial_schema

Revision ID: dfdf63f603f6
Revises: 
Create Date: 2026-10-20 12:35:14.530971

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'dfdf63f603f6'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('departments',
    sa.Column('department_id', sa.String(length=10), nullable=False),
    sa.Column('department_name', sa.String(length=100), nullable=False),
    sa.Column('cost_center', sa.String(length=20), nullable=False),
    sa.Column('description', sa.String(length=300), nullable=True),
    sa.PrimaryKeyConstraint('department_id')
    )
    op.create_table('roles',
    sa.Column('role_id', sa.String(length=10), nullable=False),
    sa.Column('role_title', sa.String(length=120), nullable=False),
    sa.Column('job_family', sa.String(length=80), nullable=False),
    sa.Column('level', sa.Integer(), nullable=False),
    sa.Column('overtime_eligible', sa.String(length=1), nullable=False),
    sa.Column('min_annual_ctc', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('max_annual_ctc', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('description', sa.String(length=300), nullable=True),
    sa.Column('is_billable', sa.String(length=1), nullable=False),
    sa.Column('grade', sa.String(length=20), nullable=False),
    sa.PrimaryKeyConstraint('role_id')
    )
    op.create_table('salary_components',
    sa.Column('component_id', sa.String(length=16), nullable=False),
    sa.Column('component_code', sa.String(length=30), nullable=False),
    sa.Column('component_name', sa.String(length=100), nullable=False),
    sa.Column('component_type', sa.String(length=20), nullable=False),
    sa.Column('is_taxable', sa.String(length=1), nullable=False),
    sa.Column('display_order', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('component_id'),
    sa.UniqueConstraint('component_code')
    )
    op.create_table('employees',
    sa.Column('employee_id', sa.String(length=16), nullable=False),
    sa.Column('full_name', sa.String(length=200), nullable=False),
    sa.Column('first_name', sa.String(length=80), nullable=False),
    sa.Column('last_name', sa.String(length=80), nullable=False),
    sa.Column('work_email', sa.String(length=255), nullable=False),
    sa.Column('personal_email', sa.String(length=255), nullable=True),
    sa.Column('phone', sa.String(length=30), nullable=True),
    sa.Column('date_of_birth', sa.Date(), nullable=True),
    sa.Column('gender', sa.String(length=20), nullable=True),
    sa.Column('department_id', sa.String(length=10), nullable=False),
    sa.Column('role_id', sa.String(length=10), nullable=False),
    sa.Column('manager_id', sa.String(length=16), nullable=True),
    sa.Column('hire_date', sa.Date(), nullable=False),
    sa.Column('exit_date', sa.Date(), nullable=True),
    sa.Column('employment_status', sa.String(length=20), nullable=False),
    sa.Column('employment_type', sa.String(length=20), nullable=False),
    sa.Column('work_location', sa.String(length=80), nullable=False),
    sa.Column('work_mode', sa.String(length=20), nullable=False),
    sa.Column('city', sa.String(length=80), nullable=False),
    sa.Column('state', sa.String(length=80), nullable=False),
    sa.Column('pf_applicable', sa.String(length=1), nullable=False),
    sa.Column('esi_applicable', sa.String(length=1), nullable=False),
    sa.Column('overtime_eligible', sa.String(length=1), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['department_id'], ['departments.department_id'], ),
    sa.ForeignKeyConstraint(['manager_id'], ['employees.employee_id'], ),
    sa.ForeignKeyConstraint(['role_id'], ['roles.role_id'], ),
    sa.PrimaryKeyConstraint('employee_id'),
    sa.UniqueConstraint('work_email')
    )
    with op.batch_alter_table('employees', schema=None) as batch_op:
        batch_op.create_index('ix_employees_department_id', ['department_id'], unique=False)
        batch_op.create_index('ix_employees_employment_status', ['employment_status'], unique=False)
        batch_op.create_index('ix_employees_full_name', ['full_name'], unique=False)
        batch_op.create_index('ix_employees_manager_id', ['manager_id'], unique=False)
        batch_op.create_index('ix_employees_role_id', ['role_id'], unique=False)

    op.create_table('employee_assignments',
    sa.Column('assignment_id', sa.String(length=20), nullable=False),
    sa.Column('employee_id', sa.String(length=16), nullable=False),
    sa.Column('department_id', sa.String(length=10), nullable=False),
    sa.Column('role_id', sa.String(length=10), nullable=False),
    sa.Column('manager_id', sa.String(length=16), nullable=True),
    sa.Column('effective_from', sa.Date(), nullable=False),
    sa.Column('effective_to', sa.Date(), nullable=True),
    sa.Column('reason', sa.String(length=80), nullable=False),
    sa.Column('notes', sa.String(length=300), nullable=True),
    sa.ForeignKeyConstraint(['department_id'], ['departments.department_id'], ),
    sa.ForeignKeyConstraint(['employee_id'], ['employees.employee_id'], ),
    sa.ForeignKeyConstraint(['manager_id'], ['employees.employee_id'], ),
    sa.ForeignKeyConstraint(['role_id'], ['roles.role_id'], ),
    sa.PrimaryKeyConstraint('assignment_id')
    )
    with op.batch_alter_table('employee_assignments', schema=None) as batch_op:
        batch_op.create_index('ix_assignments_dates', ['employee_id', 'effective_from'], unique=False)
        batch_op.create_index('ix_assignments_department_id', ['department_id'], unique=False)
        batch_op.create_index('ix_assignments_employee_id', ['employee_id'], unique=False)

    op.create_table('salary_revisions',
    sa.Column('revision_id', sa.String(length=20), nullable=False),
    sa.Column('employee_id', sa.String(length=16), nullable=False),
    sa.Column('effective_date', sa.Date(), nullable=False),
    sa.Column('previous_gross', sa.Numeric(precision=14, scale=2), nullable=True),
    sa.Column('new_gross', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('percent_change', sa.Numeric(precision=8, scale=4), nullable=True),
    sa.Column('reason', sa.String(length=80), nullable=False),
    sa.Column('approved_by', sa.String(length=16), nullable=True),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['employee_id'], ['employees.employee_id'], ),
    sa.PrimaryKeyConstraint('revision_id')
    )
    with op.batch_alter_table('salary_revisions', schema=None) as batch_op:
        batch_op.create_index('ix_revisions_employee_id', ['employee_id'], unique=False)

    op.create_table('salary_structures',
    sa.Column('structure_id', sa.String(length=20), nullable=False),
    sa.Column('employee_id', sa.String(length=16), nullable=False),
    sa.Column('component_id', sa.String(length=16), nullable=False),
    sa.Column('revision_id', sa.String(length=20), nullable=False),
    sa.Column('amount', sa.Numeric(precision=14, scale=2), nullable=False),
    sa.Column('currency', sa.String(length=3), nullable=False),
    sa.Column('effective_from', sa.Date(), nullable=False),
    sa.Column('effective_to', sa.Date(), nullable=True),
    sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['component_id'], ['salary_components.component_id'], ),
    sa.ForeignKeyConstraint(['employee_id'], ['employees.employee_id'], ),
    sa.ForeignKeyConstraint(['revision_id'], ['salary_revisions.revision_id'], ),
    sa.PrimaryKeyConstraint('structure_id')
    )
    with op.batch_alter_table('salary_structures', schema=None) as batch_op:
        batch_op.create_index('ix_structures_component_id', ['component_id'], unique=False)
        batch_op.create_index('ix_structures_employee_dates', ['employee_id', 'effective_from'], unique=False)



def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('salary_structures', schema=None) as batch_op:
        batch_op.drop_index('ix_structures_employee_dates')
        batch_op.drop_index('ix_structures_component_id')

    op.drop_table('salary_structures')
    with op.batch_alter_table('salary_revisions', schema=None) as batch_op:
        batch_op.drop_index('ix_revisions_employee_id')

    op.drop_table('salary_revisions')
    with op.batch_alter_table('employee_assignments', schema=None) as batch_op:
        batch_op.drop_index('ix_assignments_employee_id')
        batch_op.drop_index('ix_assignments_department_id')
        batch_op.drop_index('ix_assignments_dates')

    op.drop_table('employee_assignments')
    with op.batch_alter_table('employees', schema=None) as batch_op:
        batch_op.drop_index('ix_employees_role_id')
        batch_op.drop_index('ix_employees_manager_id')
        batch_op.drop_index('ix_employees_full_name')
        batch_op.drop_index('ix_employees_employment_status')
        batch_op.drop_index('ix_employees_department_id')

    op.drop_table('employees')
    op.drop_table('salary_components')
    op.drop_table('roles')
    op.drop_table('departments')
