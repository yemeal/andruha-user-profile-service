from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.domain.value_objects.privacy import PrivacyScope
from app.domain.value_objects.status import UserProfileStatus
from app.domain.value_objects.username import Username


@dataclass(frozen=True, slots=True)
class ShareLinkSnapshot:
    user_id: UUID
    username: str | None
    username_revision: int
    search_revision: int
    status: UserProfileStatus
    search_scope: PrivacyScope


class ShareLinkReaderProtocol(Protocol):
    """Читает профиль и настройки поиска из одного согласованного снимка."""

    async def get_by_id(self, user_id: UUID) -> ShareLinkSnapshot | None: ...

    async def get_by_username(self, username: Username) -> ShareLinkSnapshot | None: ...
