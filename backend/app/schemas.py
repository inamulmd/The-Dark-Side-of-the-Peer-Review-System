from datetime import date
from typing import Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

Role = Literal["author", "editor", "reviewer", "admin"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Address(Body):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str) -> str:
        return value.lower()


class Login(Address):
    password: SecretStr = Field(min_length=1, max_length=256)


class Registration(Login):
    display_name: str = Field(min_length=1, max_length=100)
    password: SecretStr = Field(min_length=12, max_length=256)


class Token(Body):
    token: SecretStr = Field(min_length=32, max_length=128)


class Reset(Token):
    new_password: SecretStr = Field(min_length=12, max_length=256)


class Switch(Body):
    role: Role


class Affiliation(Body):
    name: str = Field(min_length=1, max_length=160)
    starts: date
    ends: date | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if not self.name.strip() or (self.ends and self.ends < self.starts):
            raise ValueError("Check institution and dates")
        return self


class Profile(Body):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    bio: str | None = Field(default=None, max_length=1200)
    affiliations: list[Affiliation] | None = Field(default=None, max_length=12)
    domain_ids: list[UUID] | None = Field(default=None, max_length=12)

    @model_validator(mode="after")
    def validate_fields(self) -> Self:
        if not self.model_dump(exclude_none=True):
            raise ValueError("No update supplied")
        pairs = [(x.name.strip().lower(), x.starts) for x in self.affiliations or []]
        if len(set(pairs)) != len(pairs) or len(set(self.domain_ids or [])) != len(
            self.domain_ids or []
        ):
            raise ValueError("Duplicate entry")
        return self


class Grants(Body):
    roles: set[Role]
    status: Literal["active", "disabled"]


class NoticeUpdate(Body):
    read: bool
