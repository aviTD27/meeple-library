from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

from app.clock import today

Category = Literal["strategy", "family", "party", "cooperative", "card"]


def _strip(value):
    return value.strip() if isinstance(value, str) else value


# ---------- games ----------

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


class GameUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sku: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    category: Category | None = None
    min_players: int | None = Field(default=None, ge=1, le=20)
    max_players: int | None = Field(default=None, ge=1, le=20)
    playtime_minutes: int | None = Field(default=None, ge=5, le=600)
    min_age: int | None = Field(default=None, ge=3, le=18)
    copies_owned: int | None = Field(default=None, ge=0)

    @field_validator("title", mode="before")
    @classmethod
    def trim_title(cls, value):
        return _strip(value)


class GameFields(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    title: str
    category: str
    min_players: int
    max_players: int
    playtime_minutes: int
    min_age: int
    copies_owned: int
    created_at: datetime
    updated_at: datetime


class GameOut(GameFields):
    copies_available: int


class GamePage(BaseModel):
    items: list[GameOut]
    total: int
    page: int
    page_size: int


# ---------- loans ----------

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


class LoanCreate(BaseModel):
    borrower_name: str | None = Field(default=None, min_length=1, max_length=80)
    member_id: int | None = None
    due_at: date | None = None

    @field_validator("borrower_name", mode="before")
    @classmethod
    def trim(cls, value):
        return _strip(value)

class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class LoanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    game_id: int
    borrower_name: str
    borrowed_at: date
    due_at: date
    returned_at: date | None
    member: MemberOut

    @computed_field
    @property
    def overdue(self) -> bool:
        return self.returned_at is None and self.due_at < today()


class GameDetail(GameOut):
    active_loans: list[LoanOut]