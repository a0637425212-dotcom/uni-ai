"""refresh-token reuse detection: remember the replaced token per device

Revision ID: c4d2e1b3f5a6
Revises: b3c1f0a2d9e4
Create Date: 2026-11-25 16:45:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import app.models

revision: str = "c4d2e1b3f5a6"
down_revision: str | None = "b3c1f0a2d9e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("devices", schema=None) as batch_op:
        batch_op.add_column(sa.Column("previous_refresh_hash", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("rotated_at", app.models.UTCDateTime(timezone=True), nullable=True))
        batch_op.create_index(batch_op.f("ix_devices_previous_refresh_hash"), ["previous_refresh_hash"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("devices", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_devices_previous_refresh_hash"))
        batch_op.drop_column("rotated_at")
        batch_op.drop_column("previous_refresh_hash")
