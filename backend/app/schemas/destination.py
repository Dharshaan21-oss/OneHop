import uuid

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORM, Money, http_url


class DestinationImageOut(ORM):
    image_url: str
    alt_text: str | None


class DestinationOut(ORM):
    id: uuid.UUID
    slug: str
    name: str
    city: str | None
    state_region: str | None
    country: str
    category: str
    description: str | None
    image_url: str | None
    average_rating: Money | None
    estimated_budget: Money | None
    popularity_score: Money
    latitude: Money | None
    longitude: Money | None


class DestinationDetail(DestinationOut):
    images: list[DestinationImageOut] = []
    recommended_min_days: int | None = None   # present only after the optional migration 0002
    recommended_max_days: int | None = None
    best_months: list[int] | None = None
    tags: list[str] | None = None


class DestinationIn(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{2,180}$")
    name: str = Field(min_length=1, max_length=180)
    city: str | None = None
    state_region: str | None = None
    country: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=80)
    description: str | None = None
    image_url: str | None = None
    average_rating: float | None = Field(default=None, ge=0, le=5)
    estimated_budget: float | None = Field(default=None, ge=0)
    popularity_score: float = Field(default=0, ge=0, le=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("image_url")
    @classmethod
    def _img(cls, v: str | None) -> str | None:
        return http_url(v)


class DestinationPatch(BaseModel):
    name: str | None = None
    city: str | None = None
    state_region: str | None = None
    country: str | None = None
    category: str | None = None
    description: str | None = None
    image_url: str | None = None
    average_rating: float | None = Field(default=None, ge=0, le=5)
    estimated_budget: float | None = Field(default=None, ge=0)
    popularity_score: float | None = Field(default=None, ge=0, le=100)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    is_active: bool | None = None


class SavedIn(BaseModel):
    destination_id: str = Field(min_length=1, max_length=180)  # UUID or slug


class SavedOut(BaseModel):
    destination: DestinationOut
    saved_at: str
