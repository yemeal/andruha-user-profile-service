"""Сохранять исходные координаты кадра для владельца профиля."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "profiles", sa.Column("avatar_crop", JSONB(none_as_null=True), nullable=True)
    )
    op.add_column(
        "profiles", sa.Column("banner_crop", JSONB(none_as_null=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("profiles", "banner_crop")
    op.drop_column("profiles", "avatar_crop")
