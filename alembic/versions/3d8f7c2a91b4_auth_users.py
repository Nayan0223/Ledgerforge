"""Add authenticated application users.

Revision ID: 3d8f7c2a91b4
Revises: 61b4f2d9a0c3
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "3d8f7c2a91b4"
down_revision: Union[str, Sequence[str], None] = "61b4f2d9a0c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("user_id", sa.String(length=36), primary_key=True),
        sa.Column("username", sa.String(length=255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("employee_id", sa.String(length=16), nullable=True, unique=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.employee_id"]),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_users_username", table_name="users")
    op.drop_table("users")
