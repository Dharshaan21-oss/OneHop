from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Forbidden, Unauthorized
from app.core.security import decode_access_token
from app.database.connection import get_db
from app.database.models import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise Unauthorized("Not authenticated.")
    user = db.get(User, decode_access_token(creds.credentials))
    if user is None or user.account_status != "active":
        raise Unauthorized("Invalid or expired token.")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.email.lower() not in get_settings().admin_email_set:
        raise Forbidden("Administrator access required.")
    return user
