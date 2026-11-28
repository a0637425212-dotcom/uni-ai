"""subscription manager: kind, custom provider name, reminders, notes

Revision ID: b3c1f0a2d9e4
Revises: e7efa3d53d5c
Create Date: 2026-11-25 16:20:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b3c1f0a2d9e4"
down_revision: str | None = "e7efa3d53d5c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("subscriptions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("provider_name", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("kind", sa.String(length=16), nullable=False, server_default="consumer"))
        batch_op.add_column(sa.Column("remind_days_before", sa.Integer(), nullable=False, server_default="7"))
        batch_op.add_column(sa.Column("notes", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("subscriptions", schema=None) as batch_op:
        batch_op.drop_column("notes")
        batch_op.drop_column("remind_days_before")
        batch_op.drop_column("kind")
        batch_op.drop_column("provider_name")
