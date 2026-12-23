"""Хранить ревизии ника и доступности поиска для отзыва QR."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "profiles",
        sa.Column(
            "username_revision", sa.BigInteger(), server_default="1", nullable=False
        ),
    )
    op.add_column(
        "user_settings",
        sa.Column(
            "search_revision", sa.BigInteger(), server_default="1", nullable=False
        ),
    )
    # Предыдущая версия приложения также может изменить ник или видимость.
    op.execute("""
        CREATE FUNCTION profile_username_revision() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.username IS DISTINCT FROM OLD.username THEN
                NEW.username_revision := NEW.version;
            END IF;
            RETURN NEW;
        END; $$;
    """)
    op.execute(
        "CREATE TRIGGER profile_username_revision BEFORE UPDATE ON profiles FOR EACH ROW EXECUTE FUNCTION profile_username_revision()"
    )
    op.execute("""
        CREATE FUNCTION profile_search_revision() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.privacy->>'who_can_find_by_username' IS DISTINCT FROM OLD.privacy->>'who_can_find_by_username' THEN
                NEW.search_revision := NEW.version;
            END IF;
            RETURN NEW;
        END; $$;
    """)
    op.execute(
        "CREATE TRIGGER profile_search_revision BEFORE UPDATE ON user_settings FOR EACH ROW EXECUTE FUNCTION profile_search_revision()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER profile_search_revision ON user_settings")
    op.execute("DROP FUNCTION profile_search_revision()")
    op.execute("DROP TRIGGER profile_username_revision ON profiles")
    op.execute("DROP FUNCTION profile_username_revision()")
    op.drop_column("user_settings", "search_revision")
    op.drop_column("profiles", "username_revision")
