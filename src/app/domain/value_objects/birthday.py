from datetime import date
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class BirthdayVisibility(StrEnum):
    PARTIAL = "PARTIAL"
    ALL = "ALL"
    NOBODY = "NOBODY"


class InvalidBirthdayError(Exception):
    """Дата рождения или её видимость недопустима."""


class Birthday(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    day: int = Field(ge=1, le=31)
    month: int = Field(ge=1, le=12)
    year: int | None = Field(
        default=None, ge=1, le=9999, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def valid_calendar_date(self) -> Self:
        date(self.year if self.year is not None else 2000, self.month, self.day)
        return self

    def visible_to(self, visibility: BirthdayVisibility) -> Birthday | None:
        if visibility == BirthdayVisibility.NOBODY:
            return None
        if visibility == BirthdayVisibility.ALL:
            return self
        return Birthday(day=self.day, month=self.month)

    def require_not_future(self, today: date) -> None:
        if self.year is not None and date(self.year, self.month, self.day) > today:
            raise InvalidBirthdayError()
