from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_user
from app.database.connection import get_db
from app.database.models import User, UserPreferences
from app.schemas.auth import ChangePasswordIn, PreferencesOut, PreferencesUpdate, ProfileUpdate, UserOut
from app.services import auth_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(data: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for k, v in data.model_dump(exclude_unset=True).items():
        if k == "full_name" and not (v or "").strip():
            continue
        setattr(user, k, v)
    db.commit()
    db.refresh(user)
    return user


def _prefs(db: Session, user: User) -> UserPreferences:
    p = db.get(UserPreferences, user.id)
    if p is None:  # accounts created outside the API may lack a row
        p = UserPreferences(user_id=user.id)
        db.add(p)
        db.commit()
        db.refresh(p)
    return p


@router.get("/me/preferences", response_model=PreferencesOut)
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _prefs(db, user)


@router.patch("/me/preferences", response_model=PreferencesOut)
def update_preferences(data: PreferencesUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = _prefs(db, user)
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None or k in ("preferred_climate", "default_budget"):
            setattr(p, k, v.upper() if k == "preferred_currency" and v else v)
    db.commit()
    db.refresh(p)
    return p


@router.post("/me/change-password", status_code=204)
def change_password(data: ChangePasswordIn, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    auth_service.change_password(db, user, data.current_password, data.new_password, request.cookies.get(get_settings().refresh_cookie_name))
