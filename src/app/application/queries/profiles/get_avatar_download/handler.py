from typing import Literal
from uuid import UUID

from app.application.ports.object_storage import (
    ProfileMediaDownload,
    ProfileObjectNotFoundError,
    ProfileObjectStorage,
)
from app.application.queries.profiles.get_avatar_download.query import (
    GetAvatarDownloadQuery,
)
from app.application.queries.profiles.get_my.handler import GetMyProfileHandler
from app.application.queries.profiles.get_my.query import GetMyProfileQuery
from app.application.queries.profiles.get_public.handler import GetPublicProfileHandler
from app.application.queries.profiles.get_public.query import GetPublicProfileQuery
from app.domain.value_objects.background import FileBanner


class GetAvatarDownloadHandler:
    def __init__(
        self, profiles: GetPublicProfileHandler, objects: ProfileObjectStorage
    ) -> None:
        self._profiles = profiles
        self._objects = objects

    async def __call__(self, query: GetAvatarDownloadQuery) -> ProfileMediaDownload:
        profile = await self._profiles(
            GetPublicProfileQuery(user_id=query.user_id, viewer_id=query.viewer_id)
        )
        purpose = "avatar"
        key = profile.avatar_key
        if query.media == "banner":
            purpose = "profile_banner"
            if not isinstance(profile.banner, FileBanner):
                raise ProfileObjectNotFoundError()
            key = profile.banner.poster_id if query.poster else profile.banner.object_id
        if not key:
            raise ProfileObjectNotFoundError()
        try:
            object_id = UUID(key)
        except ValueError as error:
            raise ProfileObjectNotFoundError() from error
        if query.object_id is not None and query.object_id != object_id:
            raise ProfileObjectNotFoundError()
        await self._objects.require_ready(query.user_id, object_id, purpose)
        return await self._objects.create_download(object_id, purpose)


class GetAvatarSourceHandler:
    def __init__(
        self, profiles: GetMyProfileHandler, objects: ProfileObjectStorage
    ) -> None:
        self._profiles = profiles
        self._objects = objects

    async def __call__(
        self, user_id: UUID, media: Literal["avatar", "banner"] = "avatar"
    ) -> ProfileMediaDownload:
        profile = await self._profiles(GetMyProfileQuery(user_id=user_id))
        if media == "banner":
            key = (
                profile.banner_source_key
                if isinstance(profile.banner, FileBanner)
                else None
            )
            purpose = "profile_banner_source"
        else:
            key = profile.avatar_source_key or profile.avatar_key
            purpose = "avatar"
        if not key:
            raise ProfileObjectNotFoundError()
        try:
            object_id = UUID(key)
        except ValueError as error:
            raise ProfileObjectNotFoundError() from error
        await self._objects.require_ready(user_id, object_id, purpose)
        return await self._objects.create_download(object_id, purpose)
