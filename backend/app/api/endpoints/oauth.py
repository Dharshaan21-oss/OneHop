import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.endpoints.auth import _ctx, _set_cookie
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.database.connection import get_db
from app.integrations.oauth.google import GoogleAuthError, GoogleOAuth, get_google
from app.middleware.ratelimit import limit
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("onehop.oauth")
COOKIE = "onehop_oauth"


class GoogleNotConfigured(AppError):
    status_code, code = 503, "google_not_configured"


@router.get("/providers")
def providers():
    """Lets the frontend know which sign-in buttons will actually work."""
    return {"google": get_settings().google_configured}


@router.get("/google/login", dependencies=[Depends(limit("google", 30, 60))])
def google_login(google: GoogleOAuth = Depends(get_google)):
    s = get_settings()
    if not s.google_configured:
        raise GoogleNotConfigured("Google sign-in is not configured on this server.")
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    blob = jwt.encode({"state": state, "nonce": nonce, "exp": datetime.now(timezone.utc) + timedelta(minutes=10)}, s.jwt_secret.get_secret_value(), algorithm="HS256")
    resp = RedirectResponse(google.authorization_url(state, nonce), status_code=302)
    resp.set_cookie(COOKIE, blob, max_age=600, httponly=True, secure=s.cookie_secure, samesite="lax", path="/api/auth/google")
    return resp


def _fail(reason: str) -> RedirectResponse:
    log.warning("google login failed: %s", reason)
    resp = RedirectResponse(f"{get_settings().frontend_origin}/login?error=google_failed", status_code=302)
    resp.delete_cookie(COOKIE, path="/api/auth/google")
    return resp


@router.get("/google/callback", dependencies=[Depends(limit("google", 30, 60))])
def google_callback(request: Request, code: str | None = None, state: str | None = None, error: str | None = None,
                    db: Session = Depends(get_db), google: GoogleOAuth = Depends(get_google)):
    s = get_settings()
    if not s.google_configured:
        return _fail("not configured")
    if error or not code or not state:
        return _fail(f"provider error or missing params ({error or 'none'})")
    try:
        saved = jwt.decode(request.cookies.get(COOKIE, ""), s.jwt_secret.get_secret_value(), algorithms=["HS256"])
    except jwt.PyJWTError:
        return _fail("missing or expired state cookie")
    if not hmac.compare_digest(str(saved.get("state", "")), state):
        return _fail("state mismatch")
    try:
        identity = google.verify_id_token(google.exchange_code(code), saved["nonce"])
        user, raw = auth_service.login_with_google(db, identity, *_ctx(request))
    except (GoogleAuthError, AppError) as exc:
        return _fail(str(exc))
    resp = RedirectResponse(f"{s.frontend_origin}/auth/callback", status_code=302)  # no tokens in the URL; the page restores the session from the cookie
    _set_cookie(resp, raw)
    resp.delete_cookie(COOKIE, path="/api/auth/google")
    return resp
