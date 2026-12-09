"""SQLAlchemy models mapped to the EXISTING tables in onehop_schema.sql.

Nothing here creates or alters tables. Column names/types follow the SQL file exactly.
Server-side defaults (UUIDs, timestamps) and the updated_at triggers stay in PostgreSQL.
"""
import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import CHAR, Boolean, FetchedValue, SmallInteger, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, Time, text
from sqlalchemy.dialects.postgresql import ARRAY, INET, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

UUIDPK = UUID(as_uuid=True)


def pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUIDPK, primary_key=True, server_default=text("gen_random_uuid()"))


def fk(target: str, *, null: bool = False, ondelete: str | None = None):
    return mapped_column(UUIDPK, ForeignKey(target, ondelete=ondelete), nullable=null)


def now_col(null: bool = False):
    return mapped_column(DateTime(timezone=True), server_default=text("NOW()"), nullable=null)


def tstz(null: bool = True):
    return mapped_column(DateTime(timezone=True), nullable=null)


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = pk()
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    profile_image_url: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(String(30))
    country: Mapped[str | None] = mapped_column(String(100))
    bio: Mapped[str | None] = mapped_column(Text)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, server_default=text("FALSE"))
    account_status: Mapped[str] = mapped_column(String(20), server_default=text("'active'"))
    created_at: Mapped[datetime] = now_col()
    updated_at: Mapped[datetime] = now_col()
    last_login_at: Mapped[datetime | None] = tstz()
    preferences: Mapped["UserPreferences | None"] = relationship(back_populates="user", uselist=False)


class UserSession(Base):
    __tablename__ = "user_sessions"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    refresh_token_hash: Mapped[str] = mapped_column(Text, unique=True)
    user_agent: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(INET)
    expires_at: Mapped[datetime] = tstz(False)
    revoked_at: Mapped[datetime | None] = tstz()
    created_at: Mapped[datetime] = now_col()


class AuthToken(Base):
    __tablename__ = "auth_tokens"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    token_type: Mapped[str] = mapped_column(String(30))
    expires_at: Mapped[datetime] = tstz(False)
    used_at: Mapped[datetime | None] = tstz()
    created_at: Mapped[datetime] = now_col()


class UserPreferences(Base):
    __tablename__ = "user_preferences"
    user_id: Mapped[uuid.UUID] = mapped_column(UUIDPK, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    preferred_categories: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    preferred_travel_styles: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default=text("'{}'"))
    preferred_climate: Mapped[str | None] = mapped_column(Text)
    preferred_currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'INR'"))
    default_budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    trip_updates_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("TRUE"))
    expense_alerts_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("TRUE"))
    invitations_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("TRUE"))
    booking_alerts_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("TRUE"))
    marketing_emails_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("FALSE"))
    updated_at: Mapped[datetime] = now_col()
    user: Mapped[User] = relationship(back_populates="preferences")


class Destination(Base):
    __tablename__ = "destinations"
    # eager_defaults off + FetchedValue on the optional columns = they are left out of INSERT statements unless set,
    # so inserts work both before and after the optional migration 0002.
    __mapper_args__ = {"eager_defaults": False}
    id: Mapped[uuid.UUID] = pk()
    slug: Mapped[str] = mapped_column(String(180), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    city: Mapped[str | None] = mapped_column(String(120))
    state_region: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    average_rating: Mapped[Decimal | None] = mapped_column(Numeric(2, 1))
    estimated_budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    popularity_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), server_default=text("0"))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("TRUE"))
    created_at: Mapped[datetime] = now_col()
    updated_at: Mapped[datetime] = now_col()
    # Optional (migration 0002). deferred = never selected unless asked, so the app also runs before the migration.
    recommended_min_days: Mapped[int | None] = mapped_column(SmallInteger, deferred=True, server_default=FetchedValue(), info={"optional": True})
    recommended_max_days: Mapped[int | None] = mapped_column(SmallInteger, deferred=True, server_default=FetchedValue(), info={"optional": True})
    best_months: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger), deferred=True, server_default=FetchedValue(), info={"optional": True})
    tags: Mapped[list[str] | None] = mapped_column(ARRAY(Text), deferred=True, server_default=FetchedValue(), info={"optional": True})
    images: Mapped[list["DestinationImage"]] = relationship(order_by="DestinationImage.display_order", cascade="all, delete-orphan")


class DestinationImage(Base):
    __tablename__ = "destination_images"
    id: Mapped[uuid.UUID] = pk()
    destination_id: Mapped[uuid.UUID] = fk("destinations.id", ondelete="CASCADE")
    image_url: Mapped[str] = mapped_column(Text)
    alt_text: Mapped[str | None] = mapped_column(String(255))
    display_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))


class Trip(Base):
    __tablename__ = "trips"
    id: Mapped[uuid.UUID] = pk()
    created_by: Mapped[uuid.UUID] = fk("users.id", ondelete="RESTRICT")
    destination_id: Mapped[uuid.UUID | None] = fk("destinations.id", null=True, ondelete="SET NULL")
    name: Mapped[str] = mapped_column(String(180))
    destination_name: Mapped[str] = mapped_column(String(180))
    destination_country: Mapped[str | None] = mapped_column(String(120))
    cover_image_url: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    total_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'INR'"))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'upcoming'"))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now_col()
    updated_at: Mapped[datetime] = now_col()


class TripMember(Base):
    __tablename__ = "trip_members"
    id: Mapped[uuid.UUID] = pk()
    trip_id: Mapped[uuid.UUID] = fk("trips.id", ondelete="CASCADE")
    user_id: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="CASCADE")
    invited_email: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), server_default=text("'editor'"))
    invitation_status: Mapped[str] = mapped_column(String(20), server_default=text("'accepted'"))
    invited_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL")
    invited_at: Mapped[datetime] = now_col()
    joined_at: Mapped[datetime | None] = tstz()
    user: Mapped[User | None] = relationship(foreign_keys=[user_id])
    trip: Mapped[Trip] = relationship()


class SavedPlace(Base):
    __tablename__ = "saved_places"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    destination_id: Mapped[uuid.UUID] = fk("destinations.id", ondelete="CASCADE")
    saved_at: Mapped[datetime] = now_col()
    destination: Mapped[Destination] = relationship()


class ItineraryItem(Base):
    __tablename__ = "itinerary_items"
    id: Mapped[uuid.UUID] = pk()
    trip_id: Mapped[uuid.UUID] = fk("trips.id", ondelete="CASCADE")
    destination_id: Mapped[uuid.UUID | None] = fk("destinations.id", null=True, ondelete="SET NULL")
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL")
    day_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text)
    location_name: Mapped[str | None] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(80), server_default=text("'sightseeing'"))
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'INR'"))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    display_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = now_col()
    updated_at: Mapped[datetime] = now_col()


class TripRoute(Base):
    __tablename__ = "trip_routes"
    id: Mapped[uuid.UUID] = pk()
    trip_id: Mapped[uuid.UUID] = fk("trips.id", ondelete="CASCADE")
    day_number: Mapped[int] = mapped_column(Integer)
    route_name: Mapped[str | None] = mapped_column(String(180))
    travel_mode: Mapped[str | None] = mapped_column(String(30))
    distance_meters: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    duration_seconds: Mapped[int | None] = mapped_column(Integer)
    route_geojson: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = now_col()
    updated_at: Mapped[datetime] = now_col()


class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[uuid.UUID] = pk()
    trip_id: Mapped[uuid.UUID] = fk("trips.id", ondelete="CASCADE")
    paid_by: Mapped[uuid.UUID] = fk("users.id", ondelete="RESTRICT")
    created_by: Mapped[uuid.UUID | None] = fk("users.id", null=True, ondelete="SET NULL")
    title: Mapped[str] = mapped_column(String(180))
    category: Mapped[str] = mapped_column(String(80))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'INR'"))
    expense_date: Mapped[date] = mapped_column(Date, server_default=text("CURRENT_DATE"))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now_col()
    updated_at: Mapped[datetime] = now_col()
    splits: Mapped[list["ExpenseSplit"]] = relationship(cascade="all, delete-orphan", order_by="ExpenseSplit.user_id")
    payer: Mapped[User] = relationship(foreign_keys=[paid_by])


class ExpenseSplit(Base):
    __tablename__ = "expense_splits"
    id: Mapped[uuid.UUID] = pk()
    expense_id: Mapped[uuid.UUID] = fk("expenses.id", ondelete="CASCADE")
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    share_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    is_settled: Mapped[bool] = mapped_column(Boolean, server_default=text("FALSE"))
    settled_at: Mapped[datetime | None] = tstz()
    user: Mapped[User] = relationship()


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[uuid.UUID] = pk()
    trip_id: Mapped[uuid.UUID] = fk("trips.id", ondelete="CASCADE")
    created_by: Mapped[uuid.UUID] = fk("users.id", ondelete="RESTRICT")
    title: Mapped[str] = mapped_column(String(180))
    category: Mapped[str] = mapped_column(String(40))
    provider: Mapped[str | None] = mapped_column(String(180))
    booking_reference: Mapped[str | None] = mapped_column(String(120))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default=text("0"))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default=text("'INR'"))
    booking_date: Mapped[date | None] = mapped_column(Date)
    start_datetime: Mapped[datetime | None] = tstz()
    end_datetime: Mapped[datetime | None] = tstz()
    status: Mapped[str] = mapped_column(String(20), server_default=text("'pending'"))
    provider_url: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now_col()
    updated_at: Mapped[datetime] = now_col()


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    trip_id: Mapped[uuid.UUID | None] = fk("trips.id", null=True, ondelete="CASCADE")
    category: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(180))
    message: Mapped[str] = mapped_column(Text)
    target_url: Mapped[str | None] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(Boolean, server_default=text("FALSE"))
    created_at: Mapped[datetime] = now_col()
    read_at: Mapped[datetime | None] = tstz()


class RecommendationRun(Base):
    __tablename__ = "recommendation_runs"
    id: Mapped[uuid.UUID] = pk()
    user_id: Mapped[uuid.UUID] = fk("users.id", ondelete="CASCADE")
    input_preferences: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    budget_limit: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    algorithm_version: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = now_col()
    results: Mapped[list["RecommendationResult"]] = relationship(order_by="RecommendationResult.display_order", cascade="all, delete-orphan")


class RecommendationResult(Base):
    __tablename__ = "recommendation_results"
    id: Mapped[uuid.UUID] = pk()
    run_id: Mapped[uuid.UUID] = fk("recommendation_runs.id", ondelete="CASCADE")
    destination_id: Mapped[uuid.UUID] = fk("destinations.id", ondelete="CASCADE")
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    explanation: Mapped[str | None] = mapped_column(Text)
    display_order: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    destination: Mapped[Destination] = relationship()
