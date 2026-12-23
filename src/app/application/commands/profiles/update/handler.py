from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from app.application.commands.profiles.update import UpdateProfileCommand
from app.application.dto.profiles import ProfileDTO
from app.application.ports.object_storage import (
    ProfileObjectStorage,
    ProfileStorageUnavailableError,
)
from app.application.ports.persistence.repositories import ProfileRepositoryProtocol
from app.domain.exceptions import ProfileVersionMismatchError, UserProfileNotFoundError
from app.domain.value_objects.background import FileBanner, InvalidBannerError
from app.domain.value_objects.media_crop import MediaCrop


class UpdateProfileHandler:
    def __init__(
        self,
        profiles: ProfileRepositoryProtocol,
        clock: Callable[[], datetime],
        objects: ProfileObjectStorage | None = None,
    ) -> None:
        self._profiles = profiles
        self._clock = clock
        self._objects = objects

    async def __call__(self, command: UpdateProfileCommand) -> ProfileDTO:
        profile = await self._profiles.get_by_id(command.user_id)

        if profile is None:
            raise UserProfileNotFoundError()

        if profile.version != command.expected_version:
            raise ProfileVersionMismatchError(current_version=profile.version)

        confirmed_crop: MediaCrop | None = None
        if command.change_banner and isinstance(command.banner, FileBanner):
            if command.banner_source_key is None:
                raise InvalidBannerError()
            if self._objects is None:
                raise ProfileStorageUnavailableError()
            confirmed_crop = await self._objects.require_profile_banner(
                command.user_id,
                UUID(command.banner_source_key),
                UUID(command.banner.object_id),
                UUID(command.banner.poster_id),
            )
            if command.banner_crop is not None:
                if confirmed_crop is None:
                    raise ProfileStorageUnavailableError()
                if command.banner_crop != confirmed_crop:
                    raise InvalidBannerError()
        elif command.banner_crop is not None:
            raise InvalidBannerError()

        changed = profile.update_profile(
            now=self._clock(),
            display_name=command.display_name,
            bio=command.bio,
            username=command.username,
            birthday=command.birthday,
            change_birthday=command.change_birthday,
            birthday_visibility=command.birthday_visibility,
            banner=command.banner,
            banner_source_key=command.banner_source_key,
            banner_crop=confirmed_crop,
            change_banner=command.change_banner,
            banner_visibility=command.banner_visibility,
        )

        if changed:
            profile = await self._profiles.update(
                profile,
                expected_version=command.expected_version,
            )

        return ProfileDTO.from_domain(profile)
