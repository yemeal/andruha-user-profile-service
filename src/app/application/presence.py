from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from uuid import UUID

from app.application.ports.persistence.presence import PresenceStore
from app.application.ports.persistence.unit_of_work import AsyncUOWProtocol

PRESENCE_BATCH_SIZE = 100


class ProfilePresence:
    """Читает отметки активности и записывает максимум для каждого пользователя."""

    def __init__(self, store: PresenceStore, uow: AsyncUOWProtocol) -> None:
        self._store = store
        self._uow = uow

    async def read(self, user_ids: Sequence[UUID]) -> dict[UUID, datetime | None]:
        async with self._uow:
            found = await self._store.read(user_ids)
        return {user_id: found[user_id] for user_id in user_ids if user_id in found}

    async def record(self, items: Iterable[tuple[UUID, datetime]]) -> None:
        latest: dict[UUID, datetime] = {}
        for user_id, seen_at in items:
            stamp = seen_at.astimezone(UTC)
            latest[user_id] = max(latest.get(user_id, stamp), stamp)
        async with self._uow:
            await self._store.record(latest)
