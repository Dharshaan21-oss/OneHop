import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.services import email_service
from tests.helpers import token_from

PW = "Passw0rd!x"


def signup(c, email="a@example.com", name="Asha", pw=PW):
    return c.post("/api/auth/signup", json={"full_name": name, "email": email, "password": pw})


def test_health_checks_database(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": "ok"}


def test_signup_success_hides_hash_and_creates_preferences(client):
    r = signup(client)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "a@example.com" and "password" not in body and "password_hash" not in body
    from app.database.connection import SessionLocal
    from app.database.models import User, UserPreferences
    with SessionLocal() as db:
        u = db.query(User).one()
        assert u.password_hash.startswith("$argon2")  # hashed, never plain text
        assert db.get(UserPreferences, u.id) is not None


def test_duplicate_email_rejected_case_insensitively(client):
    assert signup(client).status_code == 201
    assert signup(client, email="A@Example.com").status_code == 409


@pytest.mark.parametrize("pw", ["short1", "allletters", "12345678"])
def test_weak_passwords_rejected(client, pw):
    assert signup(client, pw=pw).status_code == 422


def test_login_success_and_me(client):
    signup(client)
    r = client.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"
    assert "onehop_refresh" in r.cookies and "HttpOnly" in r.headers["set-cookie"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.status_code == 200 and me.json()["full_name"] == "Asha"


def test_invalid_password_and_unknown_email_same_message(client):
    signup(client)
    a = client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrongpass1"})
    b = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrongpass1"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_protected_routes_reject_missing_and_bad_tokens(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/trips", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401


def test_expired_token_rejected(client, make_user):
    import jwt, uuid
    from datetime import datetime, timedelta, timezone
    s = get_settings()
    tok = jwt.encode({"sub": str(uuid.uuid4()), "type": "access", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                     s.jwt_secret.get_secret_value(), algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_refresh_rotates_and_reuse_revokes_everything():
    c = TestClient(app)
    signup(c)
    c.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    old = c.cookies.get("onehop_refresh")
    r1 = c.post("/api/auth/refresh")
    assert r1.status_code == 200
    new = c.cookies.get("onehop_refresh")
    assert new and new != old
    # replaying the OLD (already rotated) token is treated as theft
    thief = TestClient(app)
    assert thief.post("/api/auth/refresh", json={"refresh_token": old}).status_code == 401
    # ...and the legitimate newest token is now dead too
    assert c.post("/api/auth/refresh").status_code == 401


def test_logout_revokes_refresh_token():
    c = TestClient(app)
    signup(c)
    c.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    raw = c.cookies.get("onehop_refresh")
    assert c.post("/api/auth/logout").status_code == 204
    assert TestClient(app).post("/api/auth/refresh", json={"refresh_token": raw}).status_code == 401


def test_password_reset_flow_is_single_use_and_revokes_sessions():
    c = TestClient(app)
    signup(c)
    c.post("/api/auth/login", json={"email": "a@example.com", "password": PW})
    old_refresh = c.cookies.get("onehop_refresh")
    assert c.post("/api/auth/forgot-password", json={"email": "a@example.com"}).status_code == 202
    assert c.post("/api/auth/forgot-password", json={"email": "ghost@example.com"}).status_code == 202  # no enumeration
    mail = [m for m in email_service.outbox if "Reset" in m["subject"]]
    assert len(mail) == 1
    token = token_from(mail[0])
    assert c.post("/api/auth/reset-password", json={"token": token, "new_password": "NewPassw0rd"}).status_code == 204
    assert c.post("/api/auth/reset-password", json={"token": token, "new_password": "Another1234"}).status_code == 422  # one-time
    assert TestClient(app).post("/api/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401
    assert c.post("/api/auth/login", json={"email": "a@example.com", "password": PW}).status_code == 401
    assert c.post("/api/auth/login", json={"email": "a@example.com", "password": "NewPassw0rd"}).status_code == 200


def test_email_verification_one_time(client):
    signup(client)
    mail = next(m for m in email_service.outbox if "Verify" in m["subject"])
    token = token_from(mail)
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 204
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 422
    assert client.post("/api/auth/verify-email", json={"token": "x" * 40}).status_code == 422


def test_change_password(client, make_user):
    h, _ = make_user("Asha")
    assert client.post("/api/users/me/change-password", json={"current_password": "bad", "new_password": "NewPassw0rd"}, headers=h).status_code == 422
    assert client.post("/api/users/me/change-password", json={"current_password": PW, "new_password": "NewPassw0rd"}, headers=h).status_code == 204


def test_login_lockout_after_repeated_failures(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "rate_limit_enabled", True)
    signup(client)
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrongpass1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": PW}).status_code == 429
