from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MediaCrop(BaseModel):
    """Нормализованный прямоугольник на исходном изображении."""

    model_config = ConfigDict(
        frozen=True, extra="forbid", strict=True, allow_inf_nan=False
    )

    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def within_source(self) -> Self:
        if self.x + self.width > 1 + 1e-9 or self.y + self.height > 1 + 1e-9:
            raise ValueError("Crop exceeds image boundaries")
        return self
