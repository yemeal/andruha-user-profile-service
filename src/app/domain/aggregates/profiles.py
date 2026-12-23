import uuid
from datetime import datetime

from pydantic import Field

from app.domain.base import VersionedMutableEntity
from app.domain.value_objects.background import Banner, FileBanner, InvalidBannerError
from app.domain.value_objects.bio import Bio
from app.domain.value_objects.birthday import (
    Birthday,
    BirthdayVisibility,
    InvalidBirthdayError,
)
from app.domain.value_objects.display_name import (
    DEFAULT_DISPLAY_NAME,
    DisplayName,
)
from app.domain.value_objects.media_crop import MediaCrop
from app.domain.value_objects.privacy import PrivacyScope
from app.domain.value_objects.status import UserProfileStatus
from app.domain.value_objects.username import Username


class UserProfile(VersionedMutableEntity):
    """Агрегат профиля пользователя (UserProfile Aggregate Root)."""

    id: uuid.UUID = Field(
        frozen=True,
        validation_alias="user_id",
        default_factory=uuid.uuid7,
        description="Уникальный идентификатор пользователя (UUIDv7)",
    )
    username: Username | None = Field(
        frozen=True,
        default=None,
        description="Уникальный публичный никнейм пользователя",
    )
    display_name: DisplayName = Field(
        frozen=True,
        default=DEFAULT_DISPLAY_NAME,
        description="Отображаемое имя профиля",
    )
    bio: Bio | None = Field(
        frozen=True,
        default=None,
        description="Краткое описание/биография профиля",
    )
    avatar_key: str | None = Field(
        frozen=True,
        default=None,
        description="Ключ/путь к аватару в объектном хранилище",
    )
    birthday: Birthday | None = Field(default=None, frozen=True)
    avatar_source_key: str | None = Field(default=None, frozen=True)
    avatar_crop: MediaCrop | None = Field(default=None, frozen=True)
    birthday_visibility: BirthdayVisibility = Field(
        default=BirthdayVisibility.PARTIAL, frozen=True
    )
    username_revision: int = Field(default=1, ge=1, frozen=True)
    banner: Banner | None = Field(default=None, frozen=True)
    banner_source_key: str | None = Field(default=None, frozen=True)
    banner_crop: MediaCrop | None = Field(default=None, frozen=True)
    banner_visibility: PrivacyScope = Field(default=PrivacyScope.ALL, frozen=True)
    status: UserProfileStatus = Field(
        frozen=True,
        default=UserProfileStatus.ACTIVE,
        description="Текущий статус жизненного цикла профиля",
    )
    is_verified: bool = Field(
        frozen=True,
        default=False,
        description="Флаг верификации профиля администрацией",
    )

    @property
    def user_id(self) -> uuid.UUID:
        """Псевдоним id для агрегата профиля пользователя."""
        return self.id

    @property
    def is_active(self) -> bool:
        """Активен ли профиль для взаимодействия."""
        return self.status == UserProfileStatus.ACTIVE

    @property
    def is_blocked(self) -> bool:
        """Заблокирован ли профиль администратором."""
        return self.status == UserProfileStatus.BLOCKED

    def deactivate(self, now: datetime) -> None:
        """Деактивация профиля пользователем."""
        self._apply_changes(now=now, status=UserProfileStatus.DISABLED)

    def block(self, now: datetime) -> None:
        """Блокировка профиля администратором."""
        self._apply_changes(now=now, status=UserProfileStatus.BLOCKED)

    def activate(self, now: datetime) -> None:
        """Повторная активация профиля."""
        self._apply_changes(now=now, status=UserProfileStatus.ACTIVE)

    @classmethod
    def create_default(cls, user_id: uuid.UUID, now: datetime) -> UserProfile:
        """Фабрика для создания дефолтного профиля-заглушки (username изначально None)."""
        return cls(
            id=user_id,
            username=None,
            display_name=DEFAULT_DISPLAY_NAME,
            bio=None,
            avatar_key=None,
            status=UserProfileStatus.ACTIVE,
            is_verified=False,
            version=1,
            created_at=now,
            updated_at=None,
        )

    def update_profile(
        self,
        *,
        now: datetime,
        display_name: str | None = None,
        bio: str | None = None,
        username: str | None = None,
        birthday: Birthday | None = None,
        change_birthday: bool = False,
        birthday_visibility: BirthdayVisibility | None = None,
        banner: Banner | None = None,
        banner_source_key: str | None = None,
        banner_crop: MediaCrop | None = None,
        change_banner: bool = False,
        banner_visibility: PrivacyScope | None = None,
    ) -> bool:
        """Обновляет изменяемые поля профиля. Возвращает True, если было реальное изменение."""
        next_birthday = birthday if change_birthday else self.birthday
        next_visibility = (
            birthday_visibility
            if birthday_visibility is not None
            else self.birthday_visibility
        )
        if next_birthday is not None:
            next_birthday.require_not_future(now.date())
        if (
            next_birthday is None or next_birthday.year is None
        ) and next_visibility == BirthdayVisibility.ALL:
            if birthday_visibility == BirthdayVisibility.ALL:
                raise InvalidBirthdayError()
            next_visibility = BirthdayVisibility.PARTIAL
        next_username = self.username if username is None else Username(username)
        if bool(banner_source_key) != (
            change_banner and isinstance(banner, FileBanner)
        ):
            raise InvalidBannerError()
        if banner_crop is not None and not (
            change_banner and isinstance(banner, FileBanner)
        ):
            raise InvalidBannerError()
        if (
            change_banner
            and banner == self.banner
            and banner_source_key == self.banner_source_key
            and banner_crop is None
        ):
            banner_crop = self.banner_crop
        return self._apply_changes(
            now=now,
            display_name=self.display_name if display_name is None else display_name,
            bio=self.bio if bio is None else (bio or None),
            username=next_username,
            username_revision=self.version + 1
            if next_username != self.username
            else self.username_revision,
            birthday=next_birthday,
            birthday_visibility=next_visibility,
            banner=banner if change_banner else self.banner,
            banner_source_key=banner_source_key
            if change_banner
            else self.banner_source_key,
            banner_crop=banner_crop if change_banner else self.banner_crop,
            banner_visibility=banner_visibility
            if banner_visibility is not None
            else self.banner_visibility,
        )

    def update_avatar(
        self,
        avatar_key: str | None,
        now: datetime,
        source_key: str | None = None,
        crop: MediaCrop | None = None,
    ) -> bool:
        """Обновляет или удаляет (None) ключ аватара."""
        if avatar_key == self.avatar_key and source_key is None:
            source_key = self.avatar_source_key
        if (
            avatar_key == self.avatar_key
            and source_key == self.avatar_source_key
            and crop is None
        ):
            crop = self.avatar_crop
        if crop is not None and (avatar_key is None or source_key is None):
            raise ValueError("Avatar crop requires a source and an avatar")
        return self._apply_changes(
            now=now,
            avatar_key=avatar_key,
            avatar_source_key=source_key if avatar_key else None,
            avatar_crop=crop if avatar_key else None,
        )

    def verify(self, now: datetime) -> None:
        """Выдача подтверждённого статуса."""
        self._apply_changes(now=now, is_verified=True)

    def unverify(self, now: datetime) -> None:
        """Снятие подтверждённого статуса."""
        self._apply_changes(now=now, is_verified=False)
