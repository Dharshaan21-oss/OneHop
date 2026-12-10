import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.database.models import User
from app.schemas.finance import (BookingIn, BookingOut, BookingPatch, ExpenseCreate, ExpenseOut, ExpensePatch, ExpenseSummary, SplitOut,
                                 SplitPatch, SplitSpec)
from app.services import booking_service as bsvc
from app.services import expense_service as esvc

router = APIRouter(tags=["finance"])


@router.post("/trips/{trip_id}/expenses", response_model=ExpenseOut, status_code=201)
def create_expense(trip_id: uuid.UUID, data: ExpenseCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.create_expense(db, user, trip_id, data)


@router.get("/trips/{trip_id}/expenses", response_model=list[ExpenseOut])
def list_expenses(trip_id: uuid.UUID, category: str | None = None, paid_by: uuid.UUID | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.list_expenses(db, user, trip_id, category, paid_by)


@router.get("/trips/{trip_id}/expenses/summary", response_model=ExpenseSummary)
def expense_summary(trip_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.summary(db, user, trip_id)


@router.get("/expenses/{expense_id}", response_model=ExpenseOut)
def get_expense(expense_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.get_expense(db, user, expense_id)


@router.patch("/expenses/{expense_id}", response_model=ExpenseOut)
def patch_expense(expense_id: uuid.UUID, data: ExpensePatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.update_expense(db, user, expense_id, data)


@router.delete("/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    esvc.delete_expense(db, user, expense_id)


@router.post("/expenses/{expense_id}/splits", response_model=ExpenseOut)
def replace_splits(expense_id: uuid.UUID, data: SplitSpec, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.replace_splits(db, user, expense_id, data)


@router.get("/expenses/{expense_id}/splits", response_model=list[SplitOut])
def list_splits(expense_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.list_splits(db, user, expense_id)


@router.patch("/expense-splits/{split_id}", response_model=ExpenseOut)
def patch_split(split_id: uuid.UUID, data: SplitPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.set_settled(db, user, split_id, data.is_settled)


@router.post("/expense-splits/{split_id}/settle", response_model=ExpenseOut)
def settle_split(split_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return esvc.set_settled(db, user, split_id, True)


# ---- bookings (records only; no provider integrations) ----
@router.post("/trips/{trip_id}/bookings", response_model=BookingOut, status_code=201)
def create_booking(trip_id: uuid.UUID, data: BookingIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return bsvc.create_booking(db, user, trip_id, data)


@router.get("/trips/{trip_id}/bookings", response_model=list[BookingOut])
def list_bookings(trip_id: uuid.UUID, category: str | None = None, status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return bsvc.list_bookings(db, user, trip_id, category, status)


@router.get("/trips/{trip_id}/bookings/history", response_model=list[BookingOut])
def booking_history(trip_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return bsvc.booking_history(db, user, trip_id)


@router.get("/bookings/providers")
def booking_providers():
    """Which booking providers exist. Only 'internal' (record keeping) today: no real reservations are made."""
    from app.integrations.bookings.base import PROVIDERS
    return [vars(p.info) for p in PROVIDERS.values()]


@router.post("/bookings/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(booking_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return bsvc.cancel_booking(db, user, booking_id)


@router.patch("/bookings/{booking_id}", response_model=BookingOut)
def patch_booking(booking_id: uuid.UUID, data: BookingPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return bsvc.update_booking(db, user, booking_id, data)


@router.delete("/bookings/{booking_id}", status_code=204)
def delete_booking(booking_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    bsvc.delete_booking(db, user, booking_id)
