from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from app.application.commands.profiles.update_avatar import UpdateAvatarCommand
from app.application.dto import ProfileDTO
from app.application.ports.object_storage import (
    ProfileObjectStorage,
    ProfileStorageUnavailableError,
)
from app.application.ports.persistence import ProfileRepositoryProtocol
from app.domain.exceptions import ProfileVersionMismatchError, UserProfileNotFoundError


class UpdateAvatarHandler:
    def __init__(
        self,
        profiles: ProfileRepositoryProtocol,
        clock: Callable[[], datetime],
        objects: ProfileObjectStorage | None = None,
    ) -> None:
        self._profiles = profiles
        self._clock = clock
        self._objects = objects

    async def __call__(self, command: UpdateAvatarCommand) -> ProfileDTO:
        profile = await self._profiles.get_by_id(command.user_id)

        if profile is None:
            raise UserProfileNotFoundError()

        if profile.version != command.expected_version:
            raise ProfileVersionMismatchError(current_version=profile.version)

        if command.avatar_key is not None:
            if self._objects is None:
                raise ProfileStorageUnavailableError()
            await self._objects.require_ready(
                command.user_id, UUID(command.avatar_key), "avatar"
            )
            if command.source_key and command.source_key != command.avatar_key:
                await self._objects.require_ready(
                    command.user_id, UUID(command.source_key), "avatar"
                )

        changed = profile.update_avatar(
            avatar_key=command.avatar_key,
            now=self._clock(),
            source_key=command.source_key,
            crop=command.crop,
        )

        if changed:
            profile = await self._profiles.update(
                profile,
                expected_version=command.expected_version,
            )

        return ProfileDTO.from_domain(profile)
