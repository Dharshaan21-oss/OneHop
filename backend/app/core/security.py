import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings
from app.core.exceptions import Unauthorized

_hasher = PasswordHasher()
# Used to burn the same CPU time when an email is unknown (avoids user enumeration by timing).
_DUMMY_HASH = _hasher.hash("onehop-dummy-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def new_opaque_token() -> tuple[str, str]:
    """Returns (raw_token, sha256_hash). Only the hash is stored in the database."""
    raw = secrets.token_urlsafe(48)
    return raw, sha256(raw)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(user_id: uuid.UUID) -> tuple[str, int]:
    s = get_settings()
    now = utcnow()
    exp = now + timedelta(minutes=s.access_token_minutes)
    payload = {"sub": str(user_id), "type": "access", "iat": now, "exp": exp, "jti": uuid.uuid4().hex}
    return jwt.encode(payload, s.jwt_secret.get_secret_value(), algorithm=s.jwt_algorithm), s.access_token_minutes * 60


def decode_access_payload(token: str) -> dict:
    s = get_settings()
    try:
        data = jwt.decode(token, s.jwt_secret.get_secret_value(), algorithms=[s.jwt_algorithm], options={"require": ["exp", "sub"]})
        if data.get("type") != "access":
            raise Unauthorized("Invalid token.")
        uuid.UUID(data["sub"])
        return data
    except (jwt.PyJWTError, ValueError):
        raise Unauthorized("Invalid or expired token.") from None


def decode_access_token(token: str) -> uuid.UUID:
    return uuid.UUID(decode_access_payload(token)["sub"])
