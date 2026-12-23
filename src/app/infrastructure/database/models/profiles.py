from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.models.base import Base


class ProfileORM(Base):
    __tablename__ = "profiles"
    __table_args__ = (
        UniqueConstraint("username", name="profiles_username_key"),
        CheckConstraint("version > 0", name="ck_profiles_version"),
        CheckConstraint(
            "updated_at IS NULL OR updated_at > created_at",
            name="ck_profiles_timestamps",
        ),
        CheckConstraint(
            "length(btrim(display_name)) BETWEEN 1 AND 64",
            name="ck_profiles_display_name",
        ),
        CheckConstraint(
            "bio IS NULL OR (length(bio) <= 255 AND position(chr(10) in bio) = 0 "
            "AND position(chr(13) in bio) = 0)",
            name="ck_profiles_bio",
        ),
        CheckConstraint(
            "username IS NULL OR username ~ '^[a-z0-9_]{3,32}$'",
            name="ck_profiles_username",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'DISABLED', 'BLOCKED')", name="ck_profiles_status"
        ),
        CheckConstraint(
            "birthday_visibility IN ('PARTIAL', 'ALL', 'NOBODY')",
            name="ck_profiles_birthday_visibility",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    username: Mapped[str | None] = mapped_column(String(32))
    display_name: Mapped[str] = mapped_column(String(64))
    bio: Mapped[str | None] = mapped_column(String(255))
    avatar_key: Mapped[str | None] = mapped_column(Text)
    avatar_source_key: Mapped[str | None] = mapped_column(Text)
    avatar_crop: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    birthday: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    birthday_visibility: Mapped[str] = mapped_column(
        String(7), server_default="PARTIAL"
    )
    username_revision: Mapped[int] = mapped_column(BigInteger, server_default="1")
    banner: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    banner_source_key: Mapped[str | None] = mapped_column(Text)
    banner_crop: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    banner_visibility: Mapped[str] = mapped_column(String(6), server_default="ALL")
    status: Mapped[str] = mapped_column(String(8))
    is_verified: Mapped[bool] = mapped_column(Boolean)
    version: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
