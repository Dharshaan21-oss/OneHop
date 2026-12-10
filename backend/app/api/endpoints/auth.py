from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_user
from app.core.security import create_access_token
from app.database.connection import get_db
from app.database.models import User
from app.middleware.ratelimit import limit
from app.schemas.auth import EmailIn, LoginIn, RefreshIn, ResetIn, SignupIn, TokenIn, TokenOut, UserOut
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookie(resp: Response, raw: str) -> None:
    s = get_settings()
    resp.set_cookie(s.refresh_cookie_name, raw, max_age=s.refresh_token_days * 86400, httponly=True, secure=s.cookie_secure,
                    samesite="lax", path="/api/auth")


def _ctx(request: Request) -> tuple[str | None, str | None]:
    return request.headers.get("user-agent"), request.client.host if request.client else None


def _token_out(user: User) -> TokenOut:
    token, ttl = create_access_token(user.id)
    return TokenOut(access_token=token, expires_in=ttl, user=UserOut.model_validate(user))


@router.post("/signup", response_model=UserOut, status_code=201, dependencies=[Depends(limit("signup", 10, 3600))])
def signup(data: SignupIn, db: Session = Depends(get_db)):
    return auth_service.signup(db, data)


@router.post("/login", response_model=TokenOut, dependencies=[Depends(limit("login", 20, 60))])
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    user, raw = auth_service.login(db, data.email, data.password, *_ctx(request))
    _set_cookie(response, raw)
    return _token_out(user)


@router.post("/refresh", response_model=TokenOut, dependencies=[Depends(limit("refresh", 60, 60))])
def refresh(request: Request, response: Response, body: RefreshIn | None = None, db: Session = Depends(get_db)):
    raw = request.cookies.get(get_settings().refresh_cookie_name) or (body.refresh_token if body else None)
    user, new_raw = auth_service.refresh(db, raw, *_ctx(request))
    _set_cookie(response, new_raw)
    return _token_out(user)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, body: RefreshIn | None = None, db: Session = Depends(get_db)):
    name = get_settings().refresh_cookie_name
    auth_service.logout(db, request.cookies.get(name) or (body.refresh_token if body else None))
    response.delete_cookie(name, path="/api/auth")


@router.post("/logout-all", status_code=204)
def logout_all(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Sign this account out on every device (all refresh tokens revoked). Access tokens still live up to 15 minutes."""
    auth_service.revoke_all_sessions(db, user.id)
    db.commit()
    response.delete_cookie(get_settings().refresh_cookie_name, path="/api/auth")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/forgot-password", status_code=202, dependencies=[Depends(limit("forgot", 5, 3600))])
def forgot_password(data: EmailIn, db: Session = Depends(get_db)):
    auth_service.request_password_reset(db, data.email)
    return {"message": "If an account exists for that email, a reset link has been sent."}


@router.post("/reset-password", status_code=204, dependencies=[Depends(limit("reset", 10, 3600))])
def reset_password(data: ResetIn, db: Session = Depends(get_db)):
    auth_service.reset_password(db, data.token, data.new_password)


@router.post("/verify-email", status_code=204, dependencies=[Depends(limit("verify", 20, 3600))])
def verify_email(data: TokenIn, db: Session = Depends(get_db)):
    auth_service.verify_email(db, data.token)


@router.post("/resend-verification", status_code=202, dependencies=[Depends(limit("resend", 5, 3600))])
def resend_verification(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.is_email_verified:
        auth_service.send_verification_email(db, user)
    return {"message": "Verification email sent."}
