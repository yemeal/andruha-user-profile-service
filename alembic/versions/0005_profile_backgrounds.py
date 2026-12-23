"""Добавить баннер профиля и фоны чата и QR."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("avatar_source_key", sa.Text(), nullable=True))
    op.add_column(
        "profiles", sa.Column("banner", JSONB(none_as_null=True), nullable=True)
    )
    op.add_column("profiles", sa.Column("banner_source_key", sa.Text(), nullable=True))
    op.add_column(
        "profiles",
        sa.Column(
            "banner_visibility", sa.String(6), server_default="ALL", nullable=False
        ),
    )
    op.add_column(
        "user_settings",
        sa.Column(
            "chat_background", sa.String(5), server_default="auto", nullable=False
        ),
    )
    op.add_column(
        "user_settings",
        sa.Column("qr_background", JSONB(none_as_null=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("profiles", "avatar_source_key")
    op.drop_column("user_settings", "qr_background")
    op.drop_column("user_settings", "chat_background")
    op.drop_column("profiles", "banner_visibility")
    op.drop_column("profiles", "banner_source_key")
    op.drop_column("profiles", "banner")
