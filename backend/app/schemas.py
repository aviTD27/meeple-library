from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Category = Literal["strategy", "family", "party", "cooperative", "card"]


def _strip(value):
    return value.strip() if isinstance(value, str) else value


class GameCreate(BaseModel):
    sku: str = Field(pattern=r"^ASM-[0-9]{4}$")
    title: str = Field(min_length=1, max_length=120)
    category: Category
    min_players: int = Field(ge=1, le=20)
    max_players: int = Field(ge=1, le=20)
    playtime_minutes: int = Field(ge=5, le=600)
    min_age: int = Field(ge=3, le=18)
    copies_owned: int = Field(ge=0)

    @field_validator("sku", mode="before")
    @classmethod
    def upper_sku(cls, value):
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("title", mode="before")
    @classmethod
    def trim_title(cls, value):
        return _strip(value)

    @model_validator(mode="after")
    def check_players(self):
        if self.max_players < self.min_players:
            raise ValueError(
                f"max players ({self.max_players}) is below min players ({self.min_players})"
            )
        return self


class LoanImport(BaseModel):
    sku: str
    borrower_name: str = Field(min_length=1, max_length=80)
    borrowed_at: date
    due_at: date
    returned_at: date | None = None

    @field_validator("sku", "borrower_name", mode="before")
    @classmethod
    def trim(cls, value):
        return _strip(value)

    @field_validator("sku")
    @classmethod
    def upper_sku(cls, value):
        return value.upper()

    @model_validator(mode="after")
    def check_dates(self):
        if self.due_at <= self.borrowed_at:
            raise ValueError(f"due date ({self.due_at}) is not after the borrow date ({self.borrowed_at})")
        if self.returned_at and self.returned_at < self.borrowed_at:
            raise ValueError(f"return date ({self.returned_at}) is before the borrow date ({self.borrowed_at})")
        return self