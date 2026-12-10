import pytest
from pydantic import ValidationError

from app.core.config import Settings

BASE = dict(postgres_password="x", jwt_secret="s" * 40)


def test_short_jwt_secret_is_refused():
    with pytest.raises(ValidationError, match="at least 32"):
        Settings(postgres_password="x", jwt_secret="short")


def test_unsafe_production_config_is_refused():
    with pytest.raises(ValidationError, match="COOKIE_SECURE"):
        Settings(**BASE, environment="production")
    ok = Settings(**BASE, environment="production", cookie_secure=True, frontend_origin="https://onehop.example", email_mode="smtp")
    assert ok.cookie_secure


def test_database_url_escapes_special_characters_in_password():
    s = Settings(postgres_password="p@ss/w:rd#1", jwt_secret="s" * 40)
    assert "p%40ss%2Fw%3Ard%231" in s.database_url.render_as_string(hide_password=False)
    assert "p@ss" not in repr(s.database_url)   # hidden in repr


def test_security_headers_and_no_store_on_auth(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).headers["cache-control"] == "no-store"


def test_unknown_internal_error_does_not_leak_details(client, monkeypatch):
    from app.api.endpoints import destinations
    monkeypatch.setattr(destinations.svc, "search_destinations", lambda *a, **k: 1 / 0)
    from fastapi.testclient import TestClient
    from app.main import app
    r = TestClient(app, raise_server_exceptions=False).get("/api/destinations")
    assert r.status_code == 500 and r.json() == {"error": {"code": "internal_error", "message": "Something went wrong."}}


def test_models_match_the_real_database():
    """The same check you can run by hand: python -m scripts.verify_models"""
    from scripts.verify_models import main
    assert main() == 0
