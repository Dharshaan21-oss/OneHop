import uuid

from sqlalchemy.orm import Session

from app.database.models import Notification, User, UserPreferences
from app.services.email_service import queue_template
from app.websockets.hub import emit_user

# category -> preference flag that can mute it (in-app AND email)
_PREF_FLAG = {
    "trips": "trip_updates_enabled", "invitations": "invitations_enabled",
    "expenses": "expense_alerts_enabled", "bookings": "booking_alerts_enabled",
}


def notify(db: Session, user_id: uuid.UUID, category: str, title: str, message: str, trip_id: uuid.UUID | None = None,
           target_url: str | None = None, *, email: tuple[str, dict] | None = None) -> None:
    """Adds a notification (and optionally an email) to the current transaction; the caller commits.
    Respects the user's mute preferences. Live push + email happen only after the commit succeeds."""
    flag = _PREF_FLAG.get(category)
    if flag:
        prefs = db.get(UserPreferences, user_id)
        if prefs is not None and not getattr(prefs, flag):
            return
    db.add(Notification(user_id=user_id, trip_id=trip_id, category=category, title=title, message=message, target_url=target_url))
    emit_user(db, user_id, "notification.created", category=category)
    if email:
        user = db.get(User, user_id)
        if user is not None:
            kind, ctx = email
            queue_template(db, kind, user.email, name=user.full_name, **ctx)


def notify_trip_members(db: Session, trip_id: uuid.UUID, actor_id: uuid.UUID, category: str, title: str, message: str,
                        target_url: str | None = None, *, email: tuple[str, dict] | None = None) -> None:
    from app.services.access import accepted_member_ids
    for uid in accepted_member_ids(db, trip_id):
        if uid != actor_id:
            notify(db, uid, category, title, message, trip_id, target_url, email=email)
