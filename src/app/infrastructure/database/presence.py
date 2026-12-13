from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Uuid, column, or_, select, update, values
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.value_objects.status import UserProfileStatus
from app.infrastructure.database.models import ProfileORM, SettingsORM


class PostgresPresenceStore:
    """Записывает и читает отметки через первичный ключ профиля."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def read(self, user_ids: Sequence[UUID]) -> dict[UUID, datetime | None]:
        rows = await self._session.execute(
            select(ProfileORM.user_id, ProfileORM.last_seen_at)
            .join(SettingsORM, SettingsORM.user_id == ProfileORM.user_id)
            .where(
                ProfileORM.user_id.in_(user_ids),
                ProfileORM.status == UserProfileStatus.ACTIVE,
            )
        )
        return {user_id: seen_at for user_id, seen_at in rows}

    async def record(self, seen_at: Mapping[UUID, datetime]) -> None:
        batch = values(
            column("user_id", Uuid),
            column("last_seen_at", DateTime(timezone=True)),
            name="presence_batch",
        ).data(list(seen_at.items()))
        await self._session.execute(
            update(ProfileORM)
            .where(
                ProfileORM.user_id == batch.c.user_id,
                ProfileORM.status == UserProfileStatus.ACTIVE,
                or_(
                    ProfileORM.last_seen_at.is_(None),
                    ProfileORM.last_seen_at < batch.c.last_seen_at,
                ),
            )
            .values(last_seen_at=batch.c.last_seen_at)
            .execution_options(synchronize_session=False)
        )
