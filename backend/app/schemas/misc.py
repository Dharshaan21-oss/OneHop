import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, computed_field, model_validator

from app.schemas.common import ORM, Money
from app.schemas.destination import DestinationOut


class NotificationOut(ORM):
    id: uuid.UUID
    trip_id: uuid.UUID | None
    category: str
    title: str
    message: str
    target_url: str | None
    is_read: bool
    created_at: datetime
    read_at: datetime | None


class RecommendationRequest(BaseModel):
    """Anything left out falls back to the user's saved preferences. `budget` is the TOTAL for the whole group;
    it is divided by `travellers` and compared with each destination's typical cost per person."""
    categories: list[str] | None = Field(default=None, max_length=20)
    travel_styles: list[str] | None = Field(default=None, max_length=20)
    activities: list[str] | None = Field(default=None, max_length=20)
    budget: float | None = Field(default=None, ge=0)
    travellers: int = Field(default=1, ge=1, le=50)
    start_date: date | None = None
    end_date: date | None = None
    country: str | None = Field(default=None, max_length=120)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    strict_budget: bool = True
    limit: int = Field(default=12, ge=1, le=50)

    @model_validator(mode="after")
    def _dates(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class RecommendationItem(BaseModel):
    destination: DestinationOut
    score: Money
    explanation: str
    reasons: list[str] = []      # only present on a fresh run (not stored)
    warnings: list[str] = []
    breakdown: dict[str, float] = {}  # points earned per signal; see engine.WEIGHTS for the maximums


class ExcludedItem(BaseModel):
    name: str
    reason: str


class RecommendationRunOut(BaseModel):
    run_id: uuid.UUID
    created_at: datetime
    algorithm_version: str | None
    input_preferences: dict
    budget_limit: Money | None
    results: list[RecommendationItem]
    excluded: list[ExcludedItem] = []   # destinations removed by a hard constraint (first 10) and why
    excluded_count: int = 0
    message: str | None = None          # set when there are no results


class RecommendationRunSummary(BaseModel):
    run_id: uuid.UUID
    created_at: datetime
    algorithm_version: str | None
    result_count: int
    budget_limit: Money | None


class GeocodeHit(BaseModel):
    display_name: str
    latitude: float
    longitude: float
    category: str | None = None


class LatLng(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


TravelMode = Literal["driving", "walking", "cycling"]


class RouteResult(BaseModel):
    source: str  # which provider produced it, e.g. "osrm"
    is_real_road_route: bool = True
    travel_mode: str
    distance_meters: float
    duration_seconds: float
    geojson: dict
    legs: list[dict]


class TripRouteCreate(BaseModel):
    day_number: int = Field(ge=1, le=90)
    route_name: str | None = Field(default=None, max_length=180)
    travel_mode: TravelMode = "driving"
    stops: list[LatLng] = Field(min_length=2, max_length=25)


class TripRouteOut(ORM):
    id: uuid.UUID
    trip_id: uuid.UUID
    day_number: int
    route_name: str | None
    travel_mode: str | None
    distance_meters: Money | None
    duration_seconds: int | None
    route_geojson: dict | None
    created_at: datetime

    @computed_field
    @property
    def is_stale(self) -> bool:
        """True if the itinerary changed after this route was calculated."""
        return bool(((self.route_geojson or {}).get("properties") or {}).get("stale"))


class RouteRefreshIn(BaseModel):
    day_number: int = Field(ge=1, le=90)
    travel_mode: TravelMode = "driving"
