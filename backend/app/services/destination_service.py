import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload, undefer

from app.database.compat import destination_metadata_available

from app.core.exceptions import Conflict, NotFound
from app.database.models import Destination, SavedPlace, User

SORTS = {
    "popular": [Destination.popularity_score.desc(), Destination.name],
    "rating": [Destination.average_rating.desc().nulls_last(), Destination.name],
    "budget": [Destination.estimated_budget.asc().nulls_last(), Destination.name],
    "name": [Destination.name],
}


def resolve_destination(db: Session, ident: str, *, with_images: bool = False) -> Destination:
    """Accepts a UUID or a slug (the frontend uses slugs in its URLs)."""
    stmt = select(Destination).where(Destination.is_active.is_(True))
    try:
        stmt = stmt.where(Destination.id == uuid.UUID(ident))
    except ValueError:
        stmt = stmt.where(Destination.slug == ident)
    if with_images:
        stmt = stmt.options(selectinload(Destination.images))
        if destination_metadata_available():
            stmt = stmt.options(undefer(Destination.recommended_min_days), undefer(Destination.recommended_max_days), undefer(Destination.best_months), undefer(Destination.tags))
    d = db.scalar(stmt)
    if d is None:
        raise NotFound("Destination not found.")
    return d


def search_destinations(db: Session, q: str | None, country: str | None, category: str | None, min_rating: float | None,
                        max_budget: float | None, sort: str, page: int, page_size: int):
    stmt = select(Destination).where(Destination.is_active.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Destination.name.ilike(like), Destination.city.ilike(like), Destination.country.ilike(like),
                              Destination.state_region.ilike(like), Destination.description.ilike(like)))
    if country:
        stmt = stmt.where(func.lower(Destination.country) == country.lower())
    if category:
        stmt = stmt.where(func.lower(Destination.category) == category.lower())
    if min_rating is not None:
        stmt = stmt.where(Destination.average_rating >= min_rating)
    if max_budget is not None:
        stmt = stmt.where(Destination.estimated_budget <= max_budget)
    total = db.scalar(stmt.with_only_columns(func.count(Destination.id))) or 0
    items = db.scalars(stmt.order_by(*SORTS[sort]).offset((page - 1) * page_size).limit(page_size)).all()
    return items, total


def save_place(db: Session, user: User, ident: str) -> SavedPlace:
    d = resolve_destination(db, ident)
    if db.scalar(select(SavedPlace.id).where(SavedPlace.user_id == user.id, SavedPlace.destination_id == d.id)):
        raise Conflict("Already saved.", code="already_saved")
    sp = SavedPlace(user_id=user.id, destination_id=d.id)
    db.add(sp)
    db.commit()
    db.refresh(sp)
    return sp


def remove_saved(db: Session, user: User, ident: str) -> None:
    d = resolve_destination(db, ident)
    sp = db.scalar(select(SavedPlace).where(SavedPlace.user_id == user.id, SavedPlace.destination_id == d.id))
    if sp is None:
        raise NotFound("This destination is not in your saved places.")
    db.delete(sp)
    db.commit()
