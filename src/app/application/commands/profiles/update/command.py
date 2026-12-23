import uuid

from pydantic import Field, field_validator

from app.application.commands.base import BaseCommand
from app.application.dto.profiles import ProfileDTO
from app.domain.value_objects.background import Banner
from app.domain.value_objects.birthday import Birthday, BirthdayVisibility
from app.domain.value_objects.media_crop import MediaCrop
from app.domain.value_objects.privacy import PrivacyScope


class UpdateProfileCommand(BaseCommand[ProfileDTO]):
    """
    Команда обновления изменяемых текстовых полей профиля пользователя.
    """

    user_id: uuid.UUID = Field(
        description="Идентификатор обновляемого пользователя (UUIDv7)",
    )
    expected_version: int = Field(
        ge=1,
        description="Ожидаемый номер версии профиля для оптимистической блокировки (OCC)",
    )
    display_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description="Новое отображаемое имя профиля (1..64 символа, без эмодзи)",
    )
    bio: str | None = Field(
        default=None,
        max_length=255,
        description="Новое краткое описание/биография профиля (до 255 символов, одна строка)",
    )
    username: str | None = Field(
        default=None,
        min_length=3,
        max_length=32,
        description="Новый уникальный публичный никнейм ([a-z0-9_]{3,32})",
    )
    birthday: Birthday | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    change_birthday: bool = Field(default=False, exclude_if=lambda value: not value)
    birthday_visibility: BirthdayVisibility | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    banner: Banner | None = Field(default=None, exclude_if=lambda value: value is None)
    banner_source_key: str | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    banner_crop: MediaCrop | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    change_banner: bool = Field(default=False, exclude_if=lambda value: not value)
    banner_visibility: PrivacyScope | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @field_validator("banner_source_key")
    @classmethod
    def canonical_source_id(cls, value: str | None) -> str | None:
        return str(uuid.UUID(value)) if value is not None else None
