import uuid
from decimal import Decimal
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.common import ORM, Currency, Money, NonNegMoney, http_url

TripStatusT = Literal["upcoming", "ongoing", "completed", "cancelled"]
InvitableRole = Literal["editor", "viewer"]


class TripCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    destination_name: str = Field(min_length=1, max_length=180)
    destination_id: uuid.UUID | None = None
    destination_country: str | None = Field(default=None, max_length=120)
    cover_image_url: str | None = None
    start_date: date
    end_date: date
    total_budget: NonNegMoney = Decimal("0")
    currency: Currency = "INR"
    description: str | None = Field(default=None, max_length=4000)

    @field_validator("cover_image_url")
    @classmethod
    def _img(cls, v: str | None) -> str | None:
        return http_url(v)

    @model_validator(mode="after")
    def _dates(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class TripPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    destination_name: str | None = Field(default=None, min_length=1, max_length=180)
    destination_id: uuid.UUID | None = None
    destination_country: str | None = None
    cover_image_url: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    total_budget: NonNegMoney | None = None
    description: str | None = Field(default=None, max_length=4000)
    status: Literal["cancelled", "upcoming"] | None = None  # owner only; "upcoming" re-opens a cancelled trip

    @field_validator("cover_image_url")
    @classmethod
    def _img(cls, v: str | None) -> str | None:
        return http_url(v)


class TripOut(BaseModel):
    id: uuid.UUID
    name: str
    destination_id: uuid.UUID | None
    destination_name: str
    destination_country: str | None
    cover_image_url: str | None
    start_date: date
    end_date: date
    total_budget: Money
    currency: str
    status: TripStatusT
    description: str | None
    created_by: uuid.UUID
    my_role: str
    member_count: int
    created_at: datetime


class InviteIn(BaseModel):
    email: EmailStr
    role: InvitableRole = "editor"
    message: str | None = Field(default=None, max_length=500)


class MemberPatch(BaseModel):
    role: InvitableRole


class MemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    full_name: str | None
    email: str | None
    role: str
    invitation_status: str
    invited_at: datetime
    joined_at: datetime | None


class InvitationOut(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    trip_name: str
    role: str
    invited_by_name: str | None
    invited_at: datetime


class ItineraryIn(BaseModel):
    day_number: int = Field(ge=1, le=90)
    title: str = Field(min_length=1, max_length=180)
    description: str | None = Field(default=None, max_length=4000)
    location_name: str | None = Field(default=None, max_length=255)
    category: str = Field(default="sightseeing", min_length=1, max_length=80)
    start_time: time | None = None
    end_time: time | None = None
    estimated_cost: NonNegMoney = Decimal("0")
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    destination_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _times(self):
        if self.start_time and self.end_time and self.end_time < self.start_time:
            raise ValueError("end_time must not be before start_time.")
        return self


class ItineraryPatch(BaseModel):
    day_number: int | None = Field(default=None, ge=1, le=90)
    title: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = None
    location_name: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=80)
    start_time: time | None = None
    end_time: time | None = None
    estimated_cost: NonNegMoney | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class ItineraryOut(ORM):
    id: uuid.UUID
    trip_id: uuid.UUID
    day_number: int
    title: str
    description: str | None
    location_name: str | None
    category: str
    start_time: time | None
    end_time: time | None
    estimated_cost: Money
    currency: str
    latitude: Money | None
    longitude: Money | None
    display_order: int
    created_by: uuid.UUID | None


class ReorderEntry(BaseModel):
    id: uuid.UUID
    day_number: int = Field(ge=1, le=90)
    display_order: int = Field(ge=0)


class ReorderIn(BaseModel):
    items: list[ReorderEntry] = Field(min_length=1, max_length=500)
