"""add notification scheduling

Revision ID: 20260516_0002
Revises: 20260516_0001
Create Date: 2026-05-16
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "20260516_0002"
down_revision: str | None = "20260516_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TYPE notificationstatus ADD VALUE IF NOT EXISTS 'scheduled'")
    op.add_column(
        "notifications",
        sa.Column(
            "run_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_notifications_run_at", "notifications", ["run_at"])


def downgrade() -> None:
    op.drop_index("ix_notifications_run_at", table_name="notifications")
    op.drop_column("notifications", "run_at")
