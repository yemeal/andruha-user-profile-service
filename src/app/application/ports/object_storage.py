from typing import Protocol
from uuid import UUID

from pydantic import AwareDatetime

from app.application.dto.base import BaseDTO
from app.domain.value_objects.media_crop import MediaCrop


class ProfileObjectNotFoundError(Exception):
    """Объект недоступен для использования или чтения."""


class ProfileStorageUnavailableError(Exception):
    """Не удалось получить подтверждение от Object Storage."""


class ProfileMediaDownload(BaseDTO):
    url: str
    expiresAt: AwareDatetime


class ProfileObjectStorage(Protocol):
    async def require_ready(
        self, owner_id: UUID, object_id: UUID, purpose: str
    ) -> None: ...

    async def require_profile_banner(
        self, owner_id: UUID, source_id: UUID, object_id: UUID, poster_id: UUID
    ) -> MediaCrop | None: ...

    async def create_download(
        self, object_id: UUID, purpose: str
    ) -> ProfileMediaDownload: ...
