import uuid
from typing import Self

from pydantic import Field, field_validator, model_validator

from app.application.commands.base import BaseCommand
from app.application.dto.profiles import ProfileDTO
from app.domain.value_objects.media_crop import MediaCrop


class UpdateAvatarCommand(BaseCommand[ProfileDTO]):
    """
    Команда обновления или удаления аватара профиля пользователя.
    """

    user_id: uuid.UUID = Field(
        description="Идентификатор пользователя (UUIDv7)",
    )
    expected_version: int = Field(
        ge=1,
        description="Ожидаемый номер версии профиля для оптимистической блокировки (OCC)",
    )
    avatar_key: str | None = Field(
        default=None,
        min_length=1,
        max_length=512,
        description="UUID объекта аватара (None для удаления)",
    )

    source_key: str | None = Field(default=None, exclude_if=lambda value: value is None)
    crop: MediaCrop | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def crop_requires_source(self) -> Self:
        if self.crop is not None and (
            self.avatar_key is None or self.source_key is None
        ):
            raise ValueError("Avatar crop requires a source and an avatar")
        return self

    @field_validator("avatar_key", "source_key")
    @classmethod
    def canonical_object_id(cls, value: str | None) -> str | None:
        return str(uuid.UUID(value)) if value is not None else None
