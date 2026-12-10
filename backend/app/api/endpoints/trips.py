import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.database.models import User
from app.schemas.trip import (InvitationOut, InviteIn, ItineraryIn, ItineraryOut, ItineraryPatch, MemberOut, MemberPatch, ReorderIn,
                              TripCreate, TripOut, TripPatch)
from app.services import trip_service as svc

router = APIRouter(tags=["trips"])


@router.post("/trips", response_model=TripOut, status_code=201)
def create_trip(data: TripCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.create_trip(db, user, data)


@router.get("/trips", response_model=list[TripOut])
def list_trips(status: Literal["upcoming", "ongoing", "completed", "cancelled"] | None = None, q: str | None = Query(None, max_length=100),
               user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.list_trips(db, user, status, q)


@router.get("/trips/{trip_id}", response_model=TripOut)
def get_trip(trip_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.get_trip(db, user, trip_id)


@router.patch("/trips/{trip_id}", response_model=TripOut)
def patch_trip(trip_id: uuid.UUID, data: TripPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.update_trip(db, user, trip_id, data)


@router.delete("/trips/{trip_id}", status_code=204)
def delete_trip(trip_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc.delete_trip(db, user, trip_id)


# ---- members & invitations ----
@router.get("/trips/{trip_id}/members", response_model=list[MemberOut])
def list_members(trip_id: uuid.UUID, include_inactive: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.list_members(db, user, trip_id, include_inactive)


@router.post("/trips/{trip_id}/members/invite", response_model=MemberOut, status_code=201)
def invite(trip_id: uuid.UUID, data: InviteIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.invite_member(db, user, trip_id, data)


@router.patch("/trips/{trip_id}/members/{member_id}", response_model=MemberOut)
def change_role(trip_id: uuid.UUID, member_id: uuid.UUID, data: MemberPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.change_role(db, user, trip_id, member_id, data.role)


@router.delete("/trips/{trip_id}/members/{member_id}", status_code=204)
def remove_member(trip_id: uuid.UUID, member_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc.remove_member(db, user, trip_id, member_id)


@router.get("/invitations", response_model=list[InvitationOut])
def my_invitations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.list_invitations(db, user)


@router.post("/invitations/{invitation_id}/accept", response_model=MemberOut)
def accept(invitation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.respond_invitation(db, user, invitation_id, True)


@router.post("/invitations/{invitation_id}/decline", response_model=MemberOut)
def decline(invitation_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.respond_invitation(db, user, invitation_id, False)


# ---- itinerary ----
@router.get("/trips/{trip_id}/itinerary", response_model=list[ItineraryOut])
def list_itinerary(trip_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.list_itinerary(db, user, trip_id)


@router.post("/trips/{trip_id}/itinerary", response_model=ItineraryOut, status_code=201)
def add_item(trip_id: uuid.UUID, data: ItineraryIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.add_itinerary(db, user, trip_id, data)


@router.patch("/trips/{trip_id}/itinerary/reorder", response_model=list[ItineraryOut])
def reorder(trip_id: uuid.UUID, data: ReorderIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.reorder_itinerary(db, user, trip_id, data)


@router.patch("/itinerary/{item_id}", response_model=ItineraryOut)
def patch_item(item_id: uuid.UUID, data: ItineraryPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return svc.update_itinerary(db, user, item_id, data)


@router.delete("/itinerary/{item_id}", status_code=204)
def delete_item(item_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc.delete_itinerary(db, user, item_id)
