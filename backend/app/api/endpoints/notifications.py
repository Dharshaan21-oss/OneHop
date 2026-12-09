import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFound
from app.core.security import utcnow
from app.database.connection import get_db
from app.database.models import Notification, User
from app.schemas.common import Page
from app.schemas.misc import NotificationOut

router = APIRouter(prefix="/notifications", tags=["notifications"])
CatT = Literal["trips", "invitations", "expenses", "bookings", "system"]


def _mine(db: Session, user: User, nid: uuid.UUID) -> Notification:
    n = db.scalar(select(Notification).where(Notification.id == nid, Notification.user_id == user.id))  # filter by owner: others get 404
    if n is None:
        raise NotFound("Notification not found.")
    return n


@router.get("", response_model=Page[NotificationOut])
def list_notifications(category: CatT | None = None, unread_only: bool = False, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Notification).where(Notification.user_id == user.id)
    if category:
        stmt = stmt.where(Notification.category == category)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.order_by(Notification.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=[NotificationOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)


@router.get("/unread-count")
def unread_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"unread": db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False))) or 0}


@router.post("/read-all")
def read_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    res = db.execute(update(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False)).values(is_read=True, read_at=utcnow()))
    db.commit()
    return {"updated": res.rowcount}


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = _mine(db, user, notification_id)
    if not n.is_read:
        n.is_read, n.read_at = True, utcnow()
        db.commit()
        db.refresh(n)
    return n


@router.patch("/{notification_id}/unread", response_model=NotificationOut)
def mark_unread(notification_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = _mine(db, user, notification_id)
    if n.is_read:
        n.is_read, n.read_at = False, None
        db.commit()
        db.refresh(n)
    return n


@router.delete("/{notification_id}", status_code=204)
def delete_notification(notification_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_mine(db, user, notification_id))
    db.commit()
