import time
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import get_settings
from app.integrations.oauth.google import GoogleAuthError, GoogleIdentity, GoogleOAuth, get_google
from app.main import app

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)


class Jwks:  # stands in for Google's published key set
    def get_signing_key_from_jwt(self, token):
        class K: key = KEY.public_key()
        return K()


def oauth(monkeypatch=None):
    s = get_settings()
    s.google_client_id, s.google_client_secret = "client-123", SecretStr("secret")
    return GoogleOAuth(s, http=None, jwks_client=Jwks())


def token(key=KEY, **over):
    now = datetime.now(timezone.utc)
    claims = {"iss": "https://accounts.google.com", "aud": "client-123", "sub": "g-1", "iat": now, "exp": now + timedelta(minutes=5),
              "nonce": "N1", "email": "Gina@Example.com", "email_verified": True, "name": "Gina G", **over}
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256")


@pytest.fixture(autouse=True)
def restore_google_settings():
    s = get_settings()
    before = (s.google_client_id, s.google_client_secret)
    yield
    s.google_client_id, s.google_client_secret = before
    app.dependency_overrides.clear()


def test_valid_id_token_is_accepted_and_email_lowercased():
    ident = oauth().verify_id_token(token(), "N1")
    assert ident.email == "gina@example.com" and ident.name == "Gina G"


@pytest.mark.parametrize("label,tok,nonce", [
    ("wrong audience", lambda: token(aud="someone-else"), "N1"),
    ("wrong nonce", lambda: token(), "OTHER"),
    ("expired", lambda: token(exp=datetime.now(timezone.utc) - timedelta(minutes=1)), "N1"),
    ("email not verified", lambda: token(email_verified=False), "N1"),
    ("no email", lambda: token(email=None), "N1"),
    ("wrong issuer", lambda: token(iss="https://evil.example"), "N1"),
    ("signed with a different key", lambda: token(key=OTHER), "N1"),
    ("garbage", lambda: "not.a.jwt", "N1"),
])
def test_bad_id_tokens_are_rejected(label, tok, nonce):
    with pytest.raises(GoogleAuthError):
        oauth().verify_id_token(tok(), nonce)


def test_authorization_url_contains_state_nonce_and_scopes():
    url = oauth().authorization_url("S1", "N1")
    q = parse_qs(urlparse(url).query)
    assert url.startswith("https://accounts.google.com/") and q["state"] == ["S1"] and q["nonce"] == ["N1"]
    assert q["client_id"] == ["client-123"] and "openid" in q["scope"][0] and q["response_type"] == ["code"]


class FakeGoogle(GoogleOAuth):
    def __init__(self, ident: GoogleIdentity | None = None, fail=False):
        self.s = get_settings()
        self.ident, self.fail, self.seen_nonce = ident, fail, None

    def exchange_code(self, code):
        if self.fail:
            raise GoogleAuthError("boom")
        return "id-token"

    def verify_id_token(self, id_token, nonce):
        self.seen_nonce = nonce
        return self.ident


IDENT = GoogleIdentity(sub="g-1", email="gina@example.com", name="Gina G", picture="https://img.example/g.png")


def start(c):
    r = c.get("/api/auth/google/login", follow_redirects=False)
    q = parse_qs(urlparse(r.headers["location"]).query)
    return r, q["state"][0], q["nonce"][0]


def test_providers_and_not_configured(client):
    s = get_settings()
    s.google_client_id, s.google_client_secret = "", SecretStr("")
    assert client.get("/api/auth/providers").json() == {"google": False}
    assert client.get("/api/auth/google/login", follow_redirects=False).status_code == 503


def test_login_redirects_to_google_and_sets_httponly_state_cookie():
    oauth()
    c = TestClient(app)
    r, state, nonce = start(c)
    assert r.status_code == 302 and "accounts.google.com" in r.headers["location"] and state and nonce
    assert "onehop_oauth" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]
    assert c.get("/api/auth/providers").json() == {"google": True}


def test_full_flow_creates_verified_account_and_session():
    oauth()
    fake = FakeGoogle(IDENT)
    app.dependency_overrides[get_google] = lambda: fake
    c = TestClient(app)
    _, state, nonce = start(c)
    r = c.get(f"/api/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].endswith("/auth/callback") and "token" not in r.headers["location"]
    assert fake.seen_nonce == nonce                                    # the nonce we generated is the one that was checked
    me = c.post("/api/auth/refresh")                                   # the page restores its session from the cookie
    assert me.status_code == 200 and me.json()["user"]["email"] == "gina@example.com" and me.json()["user"]["is_email_verified"] is True
    from app.database.connection import SessionLocal
    from app.database.models import User, UserPreferences
    with SessionLocal() as db:
        u = db.query(User).one()
        assert u.password_hash.startswith("$argon2") and db.get(UserPreferences, u.id) is not None
    assert c.post("/api/auth/login", json={"email": "gina@example.com", "password": "anything12"}).status_code == 401  # no guessable password


@pytest.mark.parametrize("make_url", [
    lambda state: "/api/auth/google/callback?code=abc&state=WRONG",
    lambda state: "/api/auth/google/callback?state=" + state,
    lambda state: "/api/auth/google/callback?error=access_denied&state=" + state,
])
def test_callback_rejects_bad_state_missing_code_or_denied(make_url):
    oauth()
    app.dependency_overrides[get_google] = lambda: FakeGoogle(IDENT)
    c = TestClient(app)
    _, state, _ = start(c)
    r = c.get(make_url(state), follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"].endswith("/login?error=google_failed")
    assert c.post("/api/auth/refresh").status_code == 401              # no session was created


def test_callback_without_the_state_cookie_is_rejected():
    oauth()
    app.dependency_overrides[get_google] = lambda: FakeGoogle(IDENT)
    r = TestClient(app).get("/api/auth/google/callback?code=abc&state=whatever", follow_redirects=False)
    assert r.headers["location"].endswith("error=google_failed")


def test_google_token_failure_is_a_clean_redirect_not_a_500():
    oauth()
    app.dependency_overrides[get_google] = lambda: FakeGoogle(IDENT, fail=True)
    c = TestClient(app)
    _, state, _ = start(c)
    assert c.get(f"/api/auth/google/callback?code=abc&state={state}", follow_redirects=False).headers["location"].endswith("error=google_failed")


def test_pre_registered_unverified_account_is_taken_back_from_the_squatter():
    """Attacker registers victim@... first and knows its password. When the REAL owner signs in with Google,
    the attacker's password and sessions must stop working."""
    oauth()
    attacker = TestClient(app)
    attacker.post("/api/auth/signup", json={"full_name": "Attacker", "email": "gina@example.com", "password": "Attacker123"})
    attacker.post("/api/auth/login", json={"email": "gina@example.com", "password": "Attacker123"})
    stolen_refresh = attacker.cookies.get("onehop_refresh")
    app.dependency_overrides[get_google] = lambda: FakeGoogle(IDENT)
    owner = TestClient(app)
    _, state, _ = start(owner)
    assert owner.get(f"/api/auth/google/callback?code=abc&state={state}", follow_redirects=False).status_code == 302
    assert TestClient(app).post("/api/auth/login", json={"email": "gina@example.com", "password": "Attacker123"}).status_code == 401
    assert owner.post("/api/auth/refresh").status_code == 200                                       # the real owner is signed in
    assert TestClient(app).post("/api/auth/refresh", json={"refresh_token": stolen_refresh}).status_code == 401   # the squatter's session is dead
    assert owner.post("/api/auth/refresh").status_code == 401                                       # and replaying it also triggers theft detection


def test_verified_existing_account_keeps_its_password():
    oauth()
    from app.services import email_service
    from tests.helpers import token_from
    c = TestClient(app)
    c.post("/api/auth/signup", json={"full_name": "Gina", "email": "gina@example.com", "password": "Passw0rd!x"})
    c.post("/api/auth/verify-email", json={"token": token_from(email_service.outbox[-1])})
    app.dependency_overrides[get_google] = lambda: FakeGoogle(IDENT)
    _, state, _ = start(c)
    c.get(f"/api/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert TestClient(app).post("/api/auth/login", json={"email": "gina@example.com", "password": "Passw0rd!x"}).status_code == 200


def test_suspended_account_cannot_use_google():
    oauth()
    from app.database.connection import SessionLocal
    from app.database.models import User
    c = TestClient(app)
    c.post("/api/auth/signup", json={"full_name": "Gina", "email": "gina@example.com", "password": "Passw0rd!x"})
    with SessionLocal() as db:
        db.query(User).update({"account_status": "suspended"})
        db.commit()
    app.dependency_overrides[get_google] = lambda: FakeGoogle(IDENT)
    _, state, _ = start(c)
    r = c.get(f"/api/auth/google/callback?code=abc&state={state}", follow_redirects=False)
    assert r.headers["location"].endswith("error=google_failed") and c.post("/api/auth/refresh").status_code == 401
