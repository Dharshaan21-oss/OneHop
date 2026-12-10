import ipaddress
import logging
import uuid
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import Conflict, Unauthorized, ValidationFailed
from app.core.security import hash_password, new_opaque_token, sha256, utcnow, verify_password
from app.database.models import AuthToken, TripMember, User, UserPreferences, UserSession
from app.middleware import ratelimit
from app.schemas.auth import SignupIn
from app.services.email_service import send_template
from app.integrations.oauth.google import GoogleIdentity
import secrets
from app.services.notification_service import notify

log = logging.getLogger("onehop.auth")


def _ip(value: str | None) -> str | None:
    try:
        return str(ipaddress.ip_address(value)) if value else None
    except ValueError:
        return None


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.strip().lower()))


def signup(db: Session, data: SignupIn) -> User:
    if get_user_by_email(db, data.email):
        raise Conflict("An account with this email already exists.", code="email_taken")
    user = User(full_name=data.full_name, email=data.email.strip().lower(), password_hash=hash_password(data.password))
    db.add(user)
    db.flush()
    db.add(UserPreferences(user_id=user.id))  # default preferences row
    if not get_settings().invite_link_requires_verified_email:
        link_pending_invitations(db, user)
    db.commit()
    db.refresh(user)
    send_verification_email(db, user)
    return user


def link_pending_invitations(db: Session, user: User) -> None:
    """Attach invitations sent to this email before the account existed. Access still needs acceptance."""
    rows = db.scalars(select(TripMember).where(
        func.lower(TripMember.invited_email) == user.email.lower(), TripMember.user_id.is_(None),
        TripMember.invitation_status == "pending")).all()
    for m in rows:
        m.user_id = user.id
        notify(db, user.id, "invitations", "Trip invitation", f"You have been invited to a trip as {m.role}.", m.trip_id, "/dashboard")


def _start_session(db: Session, user: User, user_agent: str | None, ip: str | None) -> str:
    raw, hashed = new_opaque_token()
    db.add(UserSession(user_id=user.id, refresh_token_hash=hashed, user_agent=(user_agent or "")[:500] or None,
                       ip_address=_ip(ip), expires_at=utcnow() + timedelta(days=get_settings().refresh_token_days)))
    return raw


def login(db: Session, email: str, password: str, user_agent: str | None, ip: str | None) -> tuple[User, str]:
    email = email.strip().lower()
    ratelimit.check_locked(email)
    user = get_user_by_email(db, email)
    ok = verify_password(password, user.password_hash if user else None)
    if not user or not ok or user.account_status != "active":
        ratelimit.record_failure(email)
        raise Unauthorized("Invalid email or password.")
    ratelimit.clear_failures(email)
    user.last_login_at = utcnow()
    raw = _start_session(db, user, user_agent, ip)
    db.commit()
    db.refresh(user)
    return user, raw


def refresh(db: Session, raw: str | None, user_agent: str | None, ip: str | None) -> tuple[User, str]:
    """Rotation: the presented token is revoked and a new one issued. Re-using a revoked token
    is treated as theft and revokes every session of that user."""
    if not raw:
        raise Unauthorized("Not signed in.")
    s = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == sha256(raw)).with_for_update())
    if s is None:
        raise Unauthorized("Invalid session.")
    if s.revoked_at is not None:
        db.execute(update(UserSession).where(UserSession.user_id == s.user_id, UserSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
        db.commit()
        log.warning("Refresh token reuse detected for user %s; all sessions revoked", s.user_id)
        raise Unauthorized("Session no longer valid. Please sign in again.")
    user = db.get(User, s.user_id)
    if s.expires_at <= utcnow() or user is None or user.account_status != "active":
        raise Unauthorized("Session expired. Please sign in again.")
    s.revoked_at = utcnow()
    new_raw = _start_session(db, user, user_agent, ip)
    db.commit()
    return user, new_raw


def logout(db: Session, raw: str | None) -> None:
    if not raw:
        return
    s = db.scalar(select(UserSession).where(UserSession.refresh_token_hash == sha256(raw)))
    if s and s.revoked_at is None:
        s.revoked_at = utcnow()
        db.commit()


def revoke_all_sessions(db: Session, user_id: uuid.UUID, except_hash: str | None = None) -> None:
    q = update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
    if except_hash:
        q = q.where(UserSession.refresh_token_hash != except_hash)
    db.execute(q.values(revoked_at=utcnow()))


def _issue_token(db: Session, user: User, token_type: str, ttl: timedelta) -> str:
    db.execute(update(AuthToken).where(AuthToken.user_id == user.id, AuthToken.token_type == token_type,
                                       AuthToken.used_at.is_(None)).values(used_at=utcnow()))  # old links die
    raw, hashed = new_opaque_token()
    db.add(AuthToken(user_id=user.id, token_hash=hashed, token_type=token_type, expires_at=utcnow() + ttl))
    db.commit()
    return raw


def _consume_token(db: Session, raw: str, token_type: str) -> User:
    t = db.scalar(select(AuthToken).where(AuthToken.token_hash == sha256(raw), AuthToken.token_type == token_type).with_for_update())
    if t is None or t.used_at is not None or t.expires_at <= utcnow():
        raise ValidationFailed("This link is invalid or has expired.", code="invalid_token")
    t.used_at = utcnow()
    user = db.get(User, t.user_id)
    if user is None:
        raise ValidationFailed("This link is invalid or has expired.", code="invalid_token")
    return user


def send_verification_email(db: Session, user: User) -> None:
    s = get_settings()
    raw = _issue_token(db, user, "email_verification", timedelta(hours=s.verify_token_hours))
    send_template("verify_email", user.email, name=user.full_name, link=f"{s.frontend_origin}/verify-email?token={raw}")


def verify_email(db: Session, raw: str) -> None:
    user = _consume_token(db, raw, "email_verification")
    user.is_email_verified = True
    link_pending_invitations(db, user)
    db.commit()


def request_password_reset(db: Session, email: str) -> None:
    """Always behaves the same whether or not the email exists (no account enumeration)."""
    user = get_user_by_email(db, email)
    if user and user.account_status == "active":
        s = get_settings()
        raw = _issue_token(db, user, "password_reset", timedelta(minutes=s.reset_token_minutes))
        send_template("reset_password", user.email, name=user.full_name, link=f"{s.frontend_origin}/reset-password?token={raw}")


def reset_password(db: Session, raw: str, new_password: str) -> None:
    user = _consume_token(db, raw, "password_reset")
    user.password_hash = hash_password(new_password)
    revoke_all_sessions(db, user.id)  # a reset signs the account out everywhere
    db.commit()


def change_password(db: Session, user: User, current: str, new: str, keep_refresh_raw: str | None) -> None:
    if not verify_password(current, user.password_hash):
        raise ValidationFailed("Current password is incorrect.", code="wrong_password")
    user.password_hash = hash_password(new)
    revoke_all_sessions(db, user.id, except_hash=sha256(keep_refresh_raw) if keep_refresh_raw else None)
    db.commit()


def login_with_google(db: Session, ident: GoogleIdentity, user_agent: str | None, ip: str | None) -> tuple[User, str]:
    """Maps a VERIFIED Google identity to a local account (matched by the email Google verified).

    Pre-hijack protection: if a password account with this email already exists but its email was never verified,
    someone else may have registered it first knowing its password. Google proves we now have the real owner, so we
    mark it verified, replace the password with a random one and sign out every old session.
    """
    user = get_user_by_email(db, ident.email)
    if user is None:
        user = User(full_name=(ident.name or ident.email.split("@")[0])[:120], email=ident.email, is_email_verified=True,
                    password_hash=hash_password(secrets.token_urlsafe(32)), profile_image_url=ident.picture)
        db.add(user)
        db.flush()
        db.add(UserPreferences(user_id=user.id))
    else:
        if user.account_status != "active":
            raise Unauthorized("Account unavailable.")
        if not user.is_email_verified:
            user.is_email_verified = True
            user.password_hash = hash_password(secrets.token_urlsafe(32))
            revoke_all_sessions(db, user.id)
        if not user.profile_image_url and ident.picture:
            user.profile_image_url = ident.picture
    link_pending_invitations(db, user)
    user.last_login_at = utcnow()
    raw = _start_session(db, user, user_agent, ip)
    db.commit()
    db.refresh(user)
    return user, raw
