import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORM, http_url, valid_password


class SignupIn(BaseModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return valid_password(v)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Full name is required.")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(ORM):
    id: uuid.UUID
    full_name: str
    email: str
    profile_image_url: str | None
    phone: str | None
    country: str | None
    bio: str | None
    is_email_verified: bool
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class RefreshIn(BaseModel):
    refresh_token: str | None = None  # normally read from the HttpOnly cookie


class EmailIn(BaseModel):
    email: EmailStr


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=300)


class ResetIn(TokenIn):
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return valid_password(v)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def _pw(cls, v: str) -> str:
        return valid_password(v)


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    country: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=1000)
    profile_image_url: str | None = None

    @field_validator("profile_image_url")
    @classmethod
    def _img(cls, v: str | None) -> str | None:
        return http_url(v)


class PreferencesOut(ORM):
    preferred_categories: list[str]
    preferred_travel_styles: list[str]
    preferred_climate: str | None
    preferred_currency: str
    default_budget: float | None
    trip_updates_enabled: bool
    expense_alerts_enabled: bool
    invitations_enabled: bool
    booking_alerts_enabled: bool
    marketing_emails_enabled: bool


class PreferencesUpdate(BaseModel):
    preferred_categories: list[str] | None = Field(default=None, max_length=20)
    preferred_travel_styles: list[str] | None = Field(default=None, max_length=20)
    preferred_climate: str | None = Field(default=None, max_length=50)
    preferred_currency: str | None = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    default_budget: float | None = Field(default=None, ge=0)
    trip_updates_enabled: bool | None = None
    expense_alerts_enabled: bool | None = None
    invitations_enabled: bool | None = None
    booking_alerts_enabled: bool | None = None
    marketing_emails_enabled: bool | None = None
