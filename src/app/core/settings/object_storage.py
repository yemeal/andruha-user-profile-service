from pydantic import AliasChoices, Field, SecretStr

from app.core.settings.base import BaseContextSettings


class ObjectStorageSettings(BaseContextSettings):
    url: str = Field(
        default="", validation_alias=AliasChoices("PROFILE_OBJECT_STORAGE_URL", "url")
    )
    service_token: SecretStr = Field(
        default=SecretStr(""),
        validation_alias=AliasChoices(
            "PROFILE_OBJECT_STORAGE_SERVICE_TOKEN", "service_token"
        ),
    )
