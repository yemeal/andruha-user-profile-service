from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID


class PresenceStore(Protocol):
    """Пакетное хранилище отметок действующих профилей."""

    async def read(self, user_ids: Sequence[UUID]) -> dict[UUID, datetime | None]: ...

    async def record(self, seen_at: Mapping[UUID, datetime]) -> None: ...
