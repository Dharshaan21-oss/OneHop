import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFound, ValidationFailed
from app.database.models import Booking, User
from app.schemas.finance import BookingIn, BookingPatch
from app.services.access import get_trip_access
from app.core.config import get_settings
from app.core.exceptions import Conflict
from app.services.notification_service import notify_trip_members
from app.websockets.hub import emit_trip


def create_booking(db: Session, user: User, trip_id: uuid.UUID, data: BookingIn) -> Booking:
    trip, _ = get_trip_access(db, trip_id, user, "editor")
    b = Booking(trip_id=trip_id, created_by=user.id, **data.model_dump(exclude={"currency"}), currency=trip.currency)
    db.add(b)
    notify_trip_members(db, trip_id, user.id, "bookings", "New booking", f"{user.full_name} saved booking “{b.title}”.", f"/trips/{trip_id}/bookings")
    emit_trip(db, trip_id, "booking.changed", user.id)
    db.commit()
    db.refresh(b)
    return b


def list_bookings(db: Session, user: User, trip_id: uuid.UUID, category: str | None, status: str | None) -> list[Booking]:
    get_trip_access(db, trip_id, user)
    stmt = select(Booking).where(Booking.trip_id == trip_id).order_by(Booking.created_at.desc())
    if category:
        stmt = stmt.where(Booking.category == category)
    if status:
        stmt = stmt.where(Booking.status == status)
    return list(db.scalars(stmt))


def _get(db: Session, user: User, booking_id: uuid.UUID, role: str) -> Booking:
    b = db.get(Booking, booking_id)
    if b is None:
        raise NotFound("Booking not found.")
    get_trip_access(db, b.trip_id, user, role)
    return b


def update_booking(db: Session, user: User, booking_id: uuid.UUID, data: BookingPatch) -> Booking:
    b = _get(db, user, booking_id, "editor")
    old_status = b.status
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is None and k in ("title", "category", "amount", "status"):
            raise ValidationFailed(f"{k} cannot be empty.")
        setattr(b, k, v)
    if b.start_datetime and b.end_datetime and b.end_datetime < b.start_datetime:
        raise ValidationFailed("end_datetime must not be before start_datetime.")
    _announce(db, user, b, changed_status=b.status != old_status)
    db.commit()
    db.refresh(b)
    return b


def _announce(db: Session, user: User, b: Booking, *, changed_status: bool) -> None:
    from app.database.models import Trip
    trip = db.get(Trip, b.trip_id)
    email = ("booking_update", {"trip_name": trip.name, "booking_title": b.title, "status": b.status,
                                "link": f"{get_settings().frontend_origin}/trips/{b.trip_id}/bookings"}) if changed_status else None  # email only when the status changes
    notify_trip_members(db, b.trip_id, user.id, "bookings", "Booking updated", f"{user.full_name} updated “{b.title}” ({b.status}).", f"/trips/{b.trip_id}/bookings", email=email)
    emit_trip(db, b.trip_id, "booking.changed", user.id)


def cancel_booking(db: Session, user: User, booking_id: uuid.UUID) -> Booking:
    """Marks OUR record as cancelled. It does not cancel anything with the airline/hotel; the user must do that."""
    b = _get(db, user, booking_id, "editor")
    if b.status == "cancelled":
        raise Conflict("This booking record is already cancelled.")
    b.status = "cancelled"
    _announce(db, user, b, changed_status=True)
    db.commit()
    db.refresh(b)
    return b


def booking_history(db: Session, user: User, trip_id: uuid.UUID) -> list[Booking]:
    """Every booking record of the trip (including cancelled ones), newest first, with created/updated times."""
    get_trip_access(db, trip_id, user)
    return list(db.scalars(select(Booking).where(Booking.trip_id == trip_id).order_by(Booking.created_at.desc())))


def delete_booking(db: Session, user: User, booking_id: uuid.UUID) -> None:
    b = _get(db, user, booking_id, "editor")
    emit_trip(db, b.trip_id, "booking.changed", user.id)
    db.delete(b)
    db.commit()
