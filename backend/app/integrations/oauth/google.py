"""Google sign-in (OAuth 2.0 authorization-code flow + OpenID Connect).

What is checked before we trust a Google login:
  * `state` (anti-CSRF) must match the value we stored in a short-lived signed cookie,
  * the ID token signature is verified against Google's published keys (JWKS),
  * `iss` is Google, `aud` is OUR client id, `exp` has not passed, and `nonce` matches the one we generated,
  * `email_verified` is true. We never use an email address that came from the browser.
"""
import hmac
import logging
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
import jwt
from jwt import PyJWKClient

from app.core.config import Settings, get_settings

log = logging.getLogger("onehop.oauth")
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")


class GoogleAuthError(Exception):
    """Any problem with the Google flow. The message is for logs only, never shown to the user."""


@dataclass
class GoogleIdentity:
    sub: str
    email: str
    name: str | None
    picture: str | None


class GoogleOAuth:
    def __init__(self, settings: Settings | None = None, http: httpx.Client | None = None, jwks_client=None):
        self.s = settings or get_settings()
        self.http = http or httpx.Client(timeout=self.s.http_timeout_seconds)
        self.jwks = jwks_client or PyJWKClient(JWKS_URL, cache_keys=True, timeout=self.s.http_timeout_seconds)

    def authorization_url(self, state: str, nonce: str) -> str:
        q = {"client_id": self.s.google_client_id, "redirect_uri": self.s.google_redirect_uri, "response_type": "code",
             "scope": "openid email profile", "state": state, "nonce": nonce, "prompt": "select_account"}
        return f"{AUTH_URL}?{urlencode(q)}"

    def exchange_code(self, code: str) -> str:
        """Back-channel request (client secret never reaches the browser). Returns the ID token."""
        try:
            r = self.http.post(TOKEN_URL, data={"code": code, "client_id": self.s.google_client_id,
                                                "client_secret": self.s.google_client_secret.get_secret_value(),
                                                "redirect_uri": self.s.google_redirect_uri, "grant_type": "authorization_code"})
            r.raise_for_status()
            token = r.json().get("id_token")
        except (httpx.HTTPError, ValueError) as exc:
            raise GoogleAuthError(f"token exchange failed: {type(exc).__name__}") from exc
        if not token:
            raise GoogleAuthError("no id_token in response")
        return token

    def verify_id_token(self, id_token: str, nonce: str) -> GoogleIdentity:
        try:
            key = self.jwks.get_signing_key_from_jwt(id_token).key
            claims = jwt.decode(id_token, key, algorithms=["RS256"], audience=self.s.google_client_id,
                                options={"require": ["exp", "iat", "iss", "aud", "sub"]})
        except (jwt.PyJWTError, httpx.HTTPError) as exc:
            raise GoogleAuthError(f"id_token rejected: {type(exc).__name__}") from exc
        if claims.get("iss") not in ISSUERS:
            raise GoogleAuthError("bad issuer")
        if not hmac.compare_digest(str(claims.get("nonce", "")), nonce):
            raise GoogleAuthError("nonce mismatch")
        if claims.get("email_verified") is not True or not claims.get("email"):
            raise GoogleAuthError("email not verified by Google")
        return GoogleIdentity(sub=claims["sub"], email=str(claims["email"]).lower(), name=claims.get("name"), picture=claims.get("picture"))


_google: GoogleOAuth | None = None


def get_google() -> GoogleOAuth:
    global _google
    if _google is None:
        _google = GoogleOAuth()
    return _google
