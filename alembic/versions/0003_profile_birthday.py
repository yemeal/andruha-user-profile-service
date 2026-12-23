"""Добавить дату рождения и разрешение на публикацию года."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "profiles", sa.Column("birthday", JSONB(none_as_null=True), nullable=True)
    )
    op.add_column(
        "profiles",
        sa.Column(
            "birthday_visibility",
            sa.String(7),
            server_default="PARTIAL",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "ck_profiles_birthday_visibility",
        "profiles",
        "birthday_visibility IN ('PARTIAL', 'ALL', 'NOBODY')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_profiles_birthday_visibility", "profiles", type_="check")
    op.drop_column("profiles", "birthday_visibility")
    op.drop_column("profiles", "birthday")
