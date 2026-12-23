from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

import httpx2
from pydantic import BaseModel, TypeAdapter

from app.application.ports.object_storage import (
    ProfileMediaDownload,
    ProfileObjectNotFoundError,
    ProfileObjectStorage,
    ProfileStorageUnavailableError,
)
from app.core.settings.object_storage import ObjectStorageSettings
from app.domain.value_objects.media_crop import MediaCrop


class ObjectDescriptor(BaseModel):
    objectId: UUID


class ProfileBannerValidation(BaseModel):
    ready: Literal[True]
    crop: MediaCrop | None = None


class HTTPObjectStorage:
    def __init__(self, client: httpx2.AsyncClient | None) -> None:
        self._client = client

    async def require_ready(
        self, owner_id: UUID, object_id: UUID, purpose: str
    ) -> None:
        response = await self._post(
            "validate-use",
            {
                "ownerId": str(owner_id),
                "purpose": purpose,
                "objectIds": [str(object_id)],
            },
        )
        try:
            objects = TypeAdapter(list[ObjectDescriptor]).validate_json(
                response.content
            )
            if [item.objectId for item in objects] != [object_id]:
                raise ValueError("unexpected object ids")
        except ValueError as error:
            raise ProfileStorageUnavailableError() from error

    async def create_download(
        self, object_id: UUID, purpose: str
    ) -> ProfileMediaDownload:
        response = await self._post(
            f"{object_id}/download-ticket", {"purpose": purpose}
        )
        try:
            ticket = ProfileMediaDownload.model_validate_json(response.content)
            url = urlsplit(ticket.url)
            if url.scheme not in {"http", "https"} or not url.hostname or url.username:
                raise ValueError("invalid storage URL")
            return ticket
        except ValueError as error:
            raise ProfileStorageUnavailableError() from error

    async def require_profile_banner(
        self, owner_id: UUID, source_id: UUID, object_id: UUID, poster_id: UUID
    ) -> MediaCrop | None:
        response = await self._post(
            "validate-profile-banner",
            {
                "ownerId": str(owner_id),
                "sourceObjectId": str(source_id),
                "objectId": str(object_id),
                "posterId": str(poster_id),
            },
        )
        try:
            return ProfileBannerValidation.model_validate_json(response.content).crop
        except ValueError as error:
            raise ProfileStorageUnavailableError() from error

    async def _post(
        self, path: str, payload: dict[str, str | list[str]]
    ) -> httpx2.Response:
        if self._client is None:
            raise ProfileStorageUnavailableError()
        try:
            response = await self._client.post(
                f"/internal/v1/objects/{path}", json=payload
            )
        except httpx2.RequestError as error:
            raise ProfileStorageUnavailableError() from error
        if response.status_code == 404:
            raise ProfileObjectNotFoundError()
        if response.status_code != 200:
            raise ProfileStorageUnavailableError()
        return response


@asynccontextmanager
async def object_storage_connection(
    settings: ObjectStorageSettings,
) -> AsyncIterator[ProfileObjectStorage]:
    token = settings.service_token.get_secret_value()
    if not settings.url or not token.strip():
        yield HTTPObjectStorage(None)
        return
    async with httpx2.AsyncClient(
        base_url=settings.url,
        headers={"X-Service-Token": token},
        timeout=2,
        trust_env=False,
    ) as client:
        yield HTTPObjectStorage(client)
