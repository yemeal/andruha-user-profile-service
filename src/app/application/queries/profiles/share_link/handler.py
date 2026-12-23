from hashlib import sha256
from hmac import compare_digest
from uuid import UUID

from app.application.dto.base import BaseDTO
from app.application.ports.persistence.readers.share_link import (
    ShareLinkReaderProtocol,
    ShareLinkSnapshot,
)
from app.application.queries.profiles.share_link.query import (
    GetShareLinkQuery,
    ResolveShareLinkQuery,
)
from app.domain.exceptions.user_profile import UserProfileNotFoundError
from app.domain.value_objects.privacy import PrivacyScope
from app.domain.value_objects.status import UserProfileStatus
from app.domain.value_objects.username import Username


class ShareLink(BaseDTO):
    username: str
    v: str


class ShareLinkTarget(BaseDTO):
    userId: UUID


def _link_for_snapshot(snapshot: ShareLinkSnapshot) -> ShareLink:
    if (
        snapshot.username is None
        or snapshot.status != UserProfileStatus.ACTIVE
        or snapshot.search_scope != PrivacyScope.ALL
    ):
        raise UserProfileNotFoundError()
    value = f"{snapshot.user_id}:{snapshot.username_revision}:{snapshot.search_revision}:{snapshot.username}"
    return ShareLink(username=snapshot.username, v=sha256(value.encode()).hexdigest())


class GetShareLinkHandler:
    def __init__(self, reader: ShareLinkReaderProtocol) -> None:
        self._reader = reader

    async def __call__(self, query: GetShareLinkQuery) -> ShareLink:
        snapshot = await self._reader.get_by_id(query.user_id)
        if snapshot is None:
            raise UserProfileNotFoundError()
        return _link_for_snapshot(snapshot)


class ResolveShareLinkHandler:
    def __init__(self, reader: ShareLinkReaderProtocol) -> None:
        self._reader = reader

    async def __call__(self, query: ResolveShareLinkQuery) -> ShareLinkTarget:
        snapshot = await self._reader.get_by_username(Username(query.username))
        if snapshot is None:
            raise UserProfileNotFoundError()
        current = _link_for_snapshot(snapshot)
        if not compare_digest(current.v.encode(), query.v.encode()):
            raise UserProfileNotFoundError()
        return ShareLinkTarget(userId=snapshot.user_id)
