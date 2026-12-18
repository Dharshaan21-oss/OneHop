import uuid

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import Conflict, Forbidden, NotFound, ValidationFailed
from app.core.security import utcnow
from app.database.models import Destination, ItineraryItem, Trip, TripMember, User
from app.schemas.trip import (InviteIn, ItineraryIn, ItineraryPatch, MemberOut, ReorderIn, TripCreate, TripOut, TripPatch)
from app.services.access import ROLE_RANK, accepted_member_ids, effective_status, get_trip_access
from app.services.destination_service import resolve_destination
from app.services.notification_service import notify, notify_trip_members
from app.services.email_service import queue_template
from app.services.route_service import mark_stale
from app.core.config import get_settings
from app.websockets.hub import emit_trip, emit_user, revoke_after_commit
from datetime import date


# ------------------------------------------------------------------ trips
def _member_counts(db: Session, trip_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not trip_ids:
        return {}
    rows = db.execute(select(TripMember.trip_id, func.count()).where(
        TripMember.trip_id.in_(trip_ids), TripMember.invitation_status == "accepted").group_by(TripMember.trip_id)).all()
    return {r[0]: r[1] for r in rows}


def trip_out(trip: Trip, role: str, count: int) -> TripOut:
    return TripOut(
        id=trip.id, name=trip.name, destination_id=trip.destination_id, destination_name=trip.destination_name,
        destination_country=trip.destination_country, cover_image_url=trip.cover_image_url, start_date=trip.start_date,
        end_date=trip.end_date, total_budget=trip.total_budget, currency=trip.currency, status=effective_status(trip),
        description=trip.description, created_by=trip.created_by, my_role=role, member_count=count, created_at=trip.created_at)


def create_trip(db: Session, user: User, data: TripCreate) -> TripOut:
    values = data.model_dump(exclude={"destination_id"})
    dest = None
    if data.destination_id:
        dest = db.get(Destination, data.destination_id)
        if dest is None:
            raise ValidationFailed("Unknown destination_id.")
        values["destination_country"] = values["destination_country"] or dest.country
        values["cover_image_url"] = values["cover_image_url"] or dest.image_url
    trip = Trip(created_by=user.id, destination_id=data.destination_id, **values)
    db.add(trip)
    db.flush()
    db.add(TripMember(trip_id=trip.id, user_id=user.id, invited_email=user.email, role="owner",
                      invitation_status="accepted", invited_by=user.id, joined_at=utcnow()))
    db.commit()
    db.refresh(trip)
    return trip_out(trip, "owner", 1)


def list_trips(db: Session, user: User, status: str | None, q: str | None) -> list[TripOut]:
    today = date.today()
    stmt = (select(Trip, TripMember.role).join(TripMember, TripMember.trip_id == Trip.id)
            .where(TripMember.user_id == user.id, TripMember.invitation_status == "accepted"))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Trip.name.ilike(like), Trip.destination_name.ilike(like)))
    if status == "cancelled":
        stmt = stmt.where(Trip.status == "cancelled")
    elif status == "upcoming":
        stmt = stmt.where(Trip.status != "cancelled", Trip.start_date > today)
    elif status == "ongoing":
        stmt = stmt.where(Trip.status != "cancelled", and_(Trip.start_date <= today, Trip.end_date >= today))
    elif status == "completed":
        stmt = stmt.where(Trip.status != "cancelled", Trip.end_date < today)
    rows = db.execute(stmt.order_by(Trip.start_date.desc())).all()
    counts = _member_counts(db, [r[0].id for r in rows])
    return [trip_out(t, role, counts.get(t.id, 1)) for t, role in rows]


def get_trip(db: Session, user: User, trip_id: uuid.UUID) -> TripOut:
    trip, member = get_trip_access(db, trip_id, user)
    return trip_out(trip, member.role, _member_counts(db, [trip.id]).get(trip.id, 1))


def update_trip(db: Session, user: User, trip_id: uuid.UUID, data: TripPatch) -> TripOut:
    trip, member = get_trip_access(db, trip_id, user, "editor")
    changes = data.model_dump(exclude_unset=True)
    if "status" in changes:
        if member.role != "owner":
            raise Forbidden("Only the owner can cancel or re-open a trip.")
        trip.status = changes.pop("status")

    if "destination_id" in changes and changes["destination_id"] is not None:
        destination = resolve_destination(db, str(changes["destination_id"]))

        changes["destination_name"] = destination.name

        if "destination_country" not in changes:
            changes["destination_country"] = destination.country

        if "cover_image_url" not in changes:
            changes["cover_image_url"] = destination.image_url

    for k, v in changes.items():
        if v is None and k in ("name", "destination_name", "start_date", "end_date", "total_budget"):
            raise ValidationFailed(f"{k} cannot be empty.")
        setattr(trip, k, v)
    if trip.end_date < trip.start_date:
        raise ValidationFailed("end_date must be on or after start_date.")
    email = None
    if any(k in data.model_dump(exclude_unset=True) for k in ("status", "start_date", "end_date")):  # important changes also go by email
        email = ("trip_update", {"trip_name": trip.name, "link": f"{get_settings().frontend_origin}/trips/{trip.id}",
                                 "change": f"{user.full_name} changed the dates or status of {trip.name} (now {effective_status(trip)}, {trip.start_date} to {trip.end_date})."})
    notify_trip_members(db, trip.id, user.id, "trips", "Trip updated", f"{user.full_name} updated {trip.name}.", f"/trips/{trip.id}", email=email)
    emit_trip(db, trip.id, "trip.updated", user.id)
    db.commit()
    db.refresh(trip)
    return trip_out(trip, member.role, _member_counts(db, [trip.id]).get(trip.id, 1))


def delete_trip(db: Session, user: User, trip_id: uuid.UUID) -> None:
    trip, _ = get_trip_access(db, trip_id, user, "owner")
    for uid in accepted_member_ids(db, trip_id):  # trip_id is None here: the notification must outlive the trip row
        if uid != user.id:
            notify(db, uid, "trips", "Trip deleted", f"{user.full_name} deleted the trip {trip.name}.")
    emit_trip(db, trip_id, "trip.deleted", user.id)
    db.delete(trip)  # children are removed by ON DELETE CASCADE in the database
    db.commit()


# ------------------------------------------------------------------ members
def _member_out(m: TripMember, u: User | None) -> MemberOut:
    return MemberOut(id=m.id, user_id=m.user_id, full_name=u.full_name if u else None, email=u.email if u else m.invited_email,
                     role=m.role, invitation_status=m.invitation_status, invited_at=m.invited_at, joined_at=m.joined_at)


def list_members(db: Session, user: User, trip_id: uuid.UUID, include_inactive: bool) -> list[MemberOut]:
    _, me = get_trip_access(db, trip_id, user)
    stmt = select(TripMember, User).outerjoin(User, User.id == TripMember.user_id).where(TripMember.trip_id == trip_id)
    if include_inactive:
        if me.role != "owner":
            raise Forbidden("Only the owner can see declined and removed members.")
    else:
        stmt = stmt.where(TripMember.invitation_status.in_(["accepted", "pending"]))
    return [_member_out(m, u) for m, u in db.execute(stmt.order_by(TripMember.invited_at)).all()]


def invite_member(db: Session, user: User, trip_id: uuid.UUID, data: InviteIn) -> MemberOut:
    trip, _ = get_trip_access(db, trip_id, user, "owner")
    email = data.email.strip().lower()
    target = db.scalar(select(User).where(func.lower(User.email) == email, User.account_status == "active"))
    conds = [func.lower(TripMember.invited_email) == email]
    if target:
        conds.append(TripMember.user_id == target.id)
    existing = db.scalar(select(TripMember).where(TripMember.trip_id == trip_id, or_(*conds)))
    if existing:
        if existing.invitation_status in ("accepted", "pending"):
            raise Conflict("This person is already a member or has a pending invitation.", code="already_invited")
        existing.role, existing.invitation_status, existing.invited_by = data.role, "pending", user.id
        existing.invited_at, existing.joined_at, existing.user_id = utcnow(), None, target.id if target else None
        m = existing
    else:
        m = TripMember(trip_id=trip_id, user_id=target.id if target else None, invited_email=email, role=data.role,
                       invitation_status="pending", invited_by=user.id)
        db.add(m)
    db.flush()
    origin = get_settings().frontend_origin
    ctx = {"inviter": user.full_name, "trip_name": trip.name, "role": data.role, "message": data.message}
    if target:  # registered: in-app notification + email (respecting their preferences)
        extra = f' Message: "{data.message}"' if data.message else ""
        notify(db, target.id, "invitations", "Trip invitation", f"{user.full_name} invited you to {trip.name} as {data.role}.{extra}", trip.id, "/dashboard",
               email=("invitation", {**ctx, "link": f"{origin}/dashboard"}))
        emit_user(db, target.id, "invitation.created", trip_id=trip.id)
    else:  # no account yet: email only; the invitation attaches once they sign up and verify this address
        queue_template(db, "invitation", email, name=None, **ctx, link=f"{origin}/signup")
    emit_trip(db, trip_id, "member.changed", user.id)
    db.commit()
    db.refresh(m)
    return _member_out(m, target)


def _invitation_for(db: Session, user: User, invitation_id: uuid.UUID) -> TripMember:
    m = db.scalar(select(TripMember).where(TripMember.id == invitation_id, TripMember.invitation_status == "pending",
                                           TripMember.user_id == user.id).with_for_update())
    if m is None:
        raise NotFound("Invitation not found.")
    return m


def list_invitations(db: Session, user: User) -> list[dict]:
    rows = db.execute(select(TripMember, Trip, User).join(Trip, Trip.id == TripMember.trip_id)
                      .outerjoin(User, User.id == TripMember.invited_by)
                      .where(TripMember.user_id == user.id, TripMember.invitation_status == "pending")
                      .order_by(TripMember.invited_at.desc())).all()
    return [dict(id=m.id, trip_id=t.id, trip_name=t.name, role=m.role, invited_by_name=u.full_name if u else None, invited_at=m.invited_at) for m, t, u in rows]


def respond_invitation(db: Session, user: User, invitation_id: uuid.UUID, accept: bool) -> MemberOut:
    m = _invitation_for(db, user, invitation_id)
    trip = db.get(Trip, m.trip_id)
    m.invitation_status = "accepted" if accept else "declined"
    if accept:
        m.joined_at = utcnow()
    if m.invited_by:
        verb = "accepted" if accept else "declined"
        notify(db, m.invited_by, "invitations", f"Invitation {verb}", f"{user.full_name} {verb} your invitation to {trip.name}.", trip.id, f"/trips/{trip.id}/members",
               email=("invitation_response", {"member": user.full_name, "trip_name": trip.name, "accepted": accept, "link": f"{get_settings().frontend_origin}/trips/{trip.id}/members"}))
    emit_trip(db, m.trip_id, "member.changed", user.id)
    db.commit()
    db.refresh(m)
    return _member_out(m, user)


def change_role(db: Session, user: User, trip_id: uuid.UUID, member_id: uuid.UUID, role: str) -> MemberOut:
    get_trip_access(db, trip_id, user, "owner")
    m = db.scalar(select(TripMember).where(TripMember.id == member_id, TripMember.trip_id == trip_id))
    if m is None:
        raise NotFound("Member not found.")
    if m.role == "owner":
        raise Forbidden("The owner's role cannot be changed.")
    m.role = role
    if m.user_id:
        notify(db, m.user_id, "trips", "Role changed", f"Your role on a trip is now {role}.", trip_id, f"/trips/{trip_id}")
    emit_trip(db, trip_id, "member.changed", user.id)
    db.commit()
    db.refresh(m)
    return _member_out(m, db.get(User, m.user_id) if m.user_id else None)


def remove_member(db: Session, user: User, trip_id: uuid.UUID, member_id: uuid.UUID) -> None:
    trip, me = get_trip_access(db, trip_id, user)
    m = db.scalar(select(TripMember).where(TripMember.id == member_id, TripMember.trip_id == trip_id))
    if m is None or m.invitation_status == "removed":
        raise NotFound("Member not found.")
    leaving = m.user_id == user.id
    if m.role == "owner":
        raise Forbidden("The owner cannot be removed. Delete the trip instead.")
    if not leaving and ROLE_RANK[me.role] < ROLE_RANK["owner"]:
        raise Forbidden("Only the owner can remove other members.")
    m.invitation_status = "removed"  # keep the row so past expenses stay explainable
    if m.user_id and not leaving:
        notify(db, m.user_id, "trips", "Removed from trip", f"You were removed from {trip.name}.", trip_id)
    emit_trip(db, trip_id, "member.changed", user.id)
    if m.user_id:
        revoke_after_commit(db, trip_id, m.user_id)
    db.commit()


# ------------------------------------------------------------------ itinerary
def _next_order(db: Session, trip_id: uuid.UUID, day: int) -> int:
    return (db.scalar(select(func.max(ItineraryItem.display_order)).where(ItineraryItem.trip_id == trip_id, ItineraryItem.day_number == day)) or -1) + 1


def list_itinerary(db: Session, user: User, trip_id: uuid.UUID) -> list[ItineraryItem]:
    get_trip_access(db, trip_id, user)
    return list(db.scalars(select(ItineraryItem).where(ItineraryItem.trip_id == trip_id)
                           .order_by(ItineraryItem.day_number, ItineraryItem.display_order, ItineraryItem.start_time)))


def add_itinerary(db: Session, user: User, trip_id: uuid.UUID, data: ItineraryIn) -> ItineraryItem:
    trip, _ = get_trip_access(db, trip_id, user, "editor")
    item = ItineraryItem(trip_id=trip_id, created_by=user.id, currency=trip.currency,
                         display_order=_next_order(db, trip_id, data.day_number), **data.model_dump())
    db.add(item)
    notify_trip_members(db, trip_id, user.id, "trips", "Itinerary updated", f"{user.full_name} added “{data.title}” to day {data.day_number}.", f"/trips/{trip_id}")
    mark_stale(db, trip_id, [data.day_number])
    emit_trip(db, trip_id, "itinerary.changed", user.id)
    db.commit()
    db.refresh(item)
    return item


def _item_for(db: Session, user: User, item_id: uuid.UUID, min_role: str) -> tuple[ItineraryItem, Trip]:
    item = db.get(ItineraryItem, item_id)
    if item is None:
        raise NotFound("Itinerary item not found.")
    trip, _ = get_trip_access(db, item.trip_id, user, min_role)  # 404 if not a member
    return item, trip


def update_itinerary(db: Session, user: User, item_id: uuid.UUID, data: ItineraryPatch) -> ItineraryItem:
    item, trip = _item_for(db, user, item_id, "editor")
    changes = data.model_dump(exclude_unset=True)
    touched_days = {item.day_number, changes.get("day_number", item.day_number)}
    if "day_number" in changes and changes["day_number"] != item.day_number:
        item.display_order = _next_order(db, item.trip_id, changes["day_number"])
    for k, v in changes.items():
        if v is None and k in ("day_number", "title", "category", "estimated_cost"):
            raise ValidationFailed(f"{k} cannot be empty.")
        setattr(item, k, v)
    if item.start_time and item.end_time and item.end_time < item.start_time:
        raise ValidationFailed("end_time must not be before start_time.")
    notify_trip_members(db, item.trip_id, user.id, "trips", "Itinerary updated", f"{user.full_name} edited “{item.title}”.", f"/trips/{item.trip_id}")
    mark_stale(db, item.trip_id, sorted(touched_days))
    emit_trip(db, item.trip_id, "itinerary.changed", user.id)
    db.commit()
    db.refresh(item)
    return item


def delete_itinerary(db: Session, user: User, item_id: uuid.UUID) -> None:
    item, _ = _item_for(db, user, item_id, "editor")
    notify_trip_members(db, item.trip_id, user.id, "trips", "Itinerary updated", f"{user.full_name} removed “{item.title}”.", f"/trips/{item.trip_id}")
    mark_stale(db, item.trip_id, [item.day_number])
    emit_trip(db, item.trip_id, "itinerary.changed", user.id)
    db.delete(item)
    db.commit()


def reorder_itinerary(db: Session, user: User, trip_id: uuid.UUID, data: ReorderIn) -> list[ItineraryItem]:
    get_trip_access(db, trip_id, user, "editor")
    ids = [e.id for e in data.items]
    if len(set(ids)) != len(ids):
        raise ValidationFailed("Duplicate item ids.")
    items = {i.id: i for i in db.scalars(select(ItineraryItem).where(ItineraryItem.trip_id == trip_id, ItineraryItem.id.in_(ids)))}
    if len(items) != len(ids):
        raise ValidationFailed("Some items do not belong to this trip.")
    days = {i.day_number for i in items.values()} | {e.day_number for e in data.items}
    for e in data.items:
        items[e.id].day_number, items[e.id].display_order = e.day_number, e.display_order
    mark_stale(db, trip_id, sorted(days))
    emit_trip(db, trip_id, "itinerary.changed", user.id)
    db.commit()
    return list_itinerary(db, user, trip_id)
