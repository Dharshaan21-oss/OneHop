from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_admin
from app.core.exceptions import Conflict
from app.database.connection import get_db
from app.database.models import Destination, SavedPlace, User
from app.schemas.common import Page
from app.database.compat import destination_metadata_available
from app.schemas.destination import DestinationImageOut, DestinationDetail, DestinationIn, DestinationOut, DestinationPatch, SavedIn, SavedOut
from app.services import destination_service as svc

router = APIRouter(tags=["destinations"])
SortT = Literal["popular", "rating", "budget", "name"]


@router.get("/destinations", response_model=Page[DestinationOut])
def list_destinations(q: str | None = Query(None, max_length=100), country: str | None = None, category: str | None = None,
                      min_rating: float | None = Query(None, ge=0, le=5), max_budget: float | None = Query(None, ge=0),
                      sort: SortT = "popular", page: int = Query(1, ge=1), page_size: int = Query(12, ge=1, le=100), db: Session = Depends(get_db)):
    items, total = svc.search_destinations(db, q, country, category, min_rating, max_budget, sort, page, page_size)
    return Page(items=[DestinationOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)


@router.get("/destinations/search", response_model=Page[DestinationOut])
def search(q: str = Query(..., min_length=1, max_length=100), page: int = Query(1, ge=1), page_size: int = Query(12, ge=1, le=100), db: Session = Depends(get_db)):
    items, total = svc.search_destinations(db, q, None, None, None, None, "popular", page, page_size)
    return Page(items=[DestinationOut.model_validate(i) for i in items], total=total, page=page, page_size=page_size)


@router.get("/destinations/categories", response_model=list[str])
def categories(db: Session = Depends(get_db)):
    return list(db.scalars(select(Destination.category).where(Destination.is_active.is_(True)).distinct().order_by(Destination.category)))


@router.get("/destinations/{destination_id}", response_model=DestinationDetail)
def get_destination(destination_id: str, db: Session = Depends(get_db)):
    d = svc.resolve_destination(db, destination_id, with_images=True)
    out = DestinationDetail.model_validate({**DestinationOut.model_validate(d).model_dump(), "images": [DestinationImageOut.model_validate(i) for i in d.images]})
    if destination_metadata_available():
        out.recommended_min_days, out.recommended_max_days, out.best_months, out.tags = d.recommended_min_days, d.recommended_max_days, d.best_months, d.tags
    return out


@router.post("/destinations", response_model=DestinationOut, status_code=201)
def create_destination(data: DestinationIn, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(Destination.id).where(Destination.slug == data.slug)):
        raise Conflict("A destination with this slug already exists.")
    d = Destination(**data.model_dump())
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


@router.patch("/destinations/{destination_id}", response_model=DestinationOut)
def patch_destination(destination_id: str, data: DestinationPatch, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    d = svc.resolve_destination(db, destination_id)
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(d, k, v)
    db.commit()
    db.refresh(d)
    return d


@router.delete("/destinations/{destination_id}", status_code=204)
def delete_destination(destination_id: str, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    d = svc.resolve_destination(db, destination_id)
    d.is_active = False  # soft delete: trips and saved lists keep their history
    db.commit()


# ---- saved places (private to the signed-in user) ----
@router.get("/saved-places", response_model=list[SavedOut])
def list_saved(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(SavedPlace).where(SavedPlace.user_id == user.id).order_by(SavedPlace.saved_at.desc())).all()
    return [SavedOut(destination=DestinationOut.model_validate(r.destination), saved_at=r.saved_at.isoformat()) for r in rows if r.destination.is_active]


@router.post("/saved-places", response_model=SavedOut, status_code=201)
def add_saved(data: SavedIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sp = svc.save_place(db, user, data.destination_id)
    return SavedOut(destination=DestinationOut.model_validate(sp.destination), saved_at=sp.saved_at.isoformat())


@router.delete("/saved-places/{destination_id}", status_code=204)
def remove_saved(destination_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc.remove_saved(db, user, destination_id)
