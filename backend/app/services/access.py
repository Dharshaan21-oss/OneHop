"""Trip authorization. Every trip-scoped endpoint goes through get_trip_access."""
import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import Forbidden, NotFound
from app.database.models import Trip, TripMember, User

ROLE_RANK = {"viewer": 1, "editor": 2, "owner": 3}


def get_trip_access(db: Session, trip_id: uuid.UUID, user: User, min_role: str = "viewer") -> tuple[Trip, TripMember]:
    """Only ACCEPTED members have access. Others get 404 so trip existence is not leaked."""
    row = db.execute(
        select(Trip, TripMember).join(TripMember, TripMember.trip_id == Trip.id)
        .where(Trip.id == trip_id, TripMember.user_id == user.id, TripMember.invitation_status == "accepted")
    ).first()
    if row is None:
        raise NotFound("Trip not found.")
    trip, member = row
    if ROLE_RANK[member.role] < ROLE_RANK[min_role]:
        raise Forbidden(f"This action requires the {min_role} role.")
    return trip, member


def accepted_member_ids(db: Session, trip_id: uuid.UUID) -> list[uuid.UUID]:
    return list(db.scalars(select(TripMember.user_id).where(
        TripMember.trip_id == trip_id, TripMember.invitation_status == "accepted", TripMember.user_id.is_not(None))))


def effective_status(trip: Trip, today: date | None = None) -> str:
    """Status shown to users: 'cancelled' is stored; the rest follows the trip dates."""
    if trip.status == "cancelled":
        return "cancelled"
    today = today or date.today()
    if trip.end_date < today:
        return "completed"
    if trip.start_date <= today:
        return "ongoing"
    return "upcoming"
