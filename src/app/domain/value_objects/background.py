from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class ColorBackground(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    kind: Literal["color"]
    color: HexColor


class GradientBackground(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    kind: Literal["gradient"]
    colors: Annotated[list[HexColor], Field(min_length=2, max_length=4)]
    format: Literal["linear", "radial", "corners"]
    angle: int = Field(ge=0, le=359, strict=True)


Background = Annotated[
    ColorBackground | GradientBackground, Field(discriminator="kind")
]


class CollectionBanner(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    kind: Literal["collection"]
    key: str = Field(pattern=r"^banner-(0[1-9]|1[0-6])$")


class FileBanner(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    kind: Literal["file"]
    object_id: str
    poster_id: str

    @field_validator("object_id", "poster_id")
    @classmethod
    def object_identifier(cls, value: str) -> str:
        return str(UUID(value))


class InvalidBannerError(Exception):
    """Файловый баннер требует подтвержденный исходник и кадр."""


Banner = Annotated[
    ColorBackground | GradientBackground | CollectionBanner | FileBanner,
    Field(discriminator="kind"),
]
ChatBackground = Literal["auto", "light", "dark"]
