import re
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import EmailStr, Field, field_validator

from app.schemas.common import CamelModel, strip_text

_PASSWORD_RULE = "Password must be at least 8 characters and contain a letter and a number."


def validate_password_strength(value: str) -> str:
    if len(value) < 8 or not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError(_PASSWORD_RULE)
    return value


class RegisterIn(CamelModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(max_length=128)
    role: Literal["freelancer", "client"]

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Full name is too short.")
        return value

    @field_validator("password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class LoginIn(CamelModel):
    email: EmailStr
    password: str = Field(max_length=128)
    remember_me: bool = True


class ChangePasswordIn(CamelModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, value: str) -> str:
        return validate_password_strength(value)


class UserOut(CamelModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    token_balance: int
    is_verified: bool = False
    avatar: str
    created_at: datetime
    # Profile fields (freelancer or client; unused ones are empty)
    title: str = ""
    location: str = ""
    hourly_rate: Decimal | None = None
    bio: str = ""
    company_name: str = ""
    skills: list[str] = []
    profile_completion: int = 0


class PublicUserOut(CamelModel):
    id: uuid.UUID
    full_name: str
    role: str
    is_verified: bool = False
    avatar: str
    title: str = ""
    location: str = ""
    hourly_rate: Decimal | None = None
    bio: str = ""
    company_name: str = ""
    skills: list[str] = []
    member_since: datetime


class TokenOut(CamelModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PasswordChangedOut(CamelModel):
    message: str
    access_token: str


class ProfileUpdateIn(CamelModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    title: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=120)
    hourly_rate: Decimal | None = Field(default=None, ge=0, le=10000)
    bio: str | None = Field(default=None, max_length=2000)
    company_name: str | None = Field(default=None, max_length=120)
    skills: list[str] | None = Field(default=None, max_length=30)

    _strip = field_validator("full_name", "title", "location", "bio", "company_name", mode="before")(strip_text)

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        seen: dict[str, str] = {}
        for raw in value:
            name = " ".join(raw.split())[:60]
            if name and name.lower() not in seen:
                seen[name.lower()] = name
        return list(seen.values())
