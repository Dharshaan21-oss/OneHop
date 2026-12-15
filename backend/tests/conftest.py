import os
import pathlib

# Must run BEFORE the app is imported. Tests only ever touch a database whose name ends in "_test".
_env = pathlib.Path("backend/.env")
if "POSTGRES_PASSWORD" not in os.environ and not (_env.exists() and "POSTGRES_PASSWORD" in _env.read_text()):
    os.environ["POSTGRES_PASSWORD"] = "test_pw_local"  # only when you have not configured one yourself
os.environ["POSTGRES_DB"] = os.environ.get("ONEHOP_TEST_DB", "onehop_test")  # e.g. onehop_meta_test = test DB with migration 0002 applied
import tempfile
os.environ["DEV_OUTBOX_DIR"] = tempfile.mkdtemp(prefix="onehop_outbox_")
os.environ.setdefault("JWT_SECRET", "test-secret-" + "x" * 40)
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["ENVIRONMENT"] = "test"
os.environ["EMAIL_MODE"] = "console"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings

assert get_settings().postgres_db.endswith("_test"), "REFUSING to run tests against a non-test database"
assert get_settings().postgres_db != "onehop_db"

from app.database.connection import engine
from app.main import app
from app.middleware import ratelimit
from app.services import email_service

TABLES = ("notifications recommendation_results recommendation_runs expense_splits expenses bookings trip_routes itinerary_items "
          "saved_places trip_members trips destination_images destinations user_preferences auth_tokens user_sessions users")


@pytest.fixture(autouse=True)
def clean_db():
    with engine.begin() as c:
        c.execute(text(f"TRUNCATE {TABLES.replace(' ', ', ')} RESTART IDENTITY CASCADE"))
    email_service.outbox.clear()
    ratelimit.reset_all()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_user(client):
    """Creates an account and returns (auth_headers, user_dict). Each user gets its own cookie-less client calls."""
    def _make(name="Asha", email=None, password="Passw0rd!x"):
        email = email or f"{name.lower()}@example.com"
        r = client.post("/api/auth/signup", json={"full_name": name, "email": email, "password": password})
        assert r.status_code == 201, r.text
        login = TestClient(app)  # separate client => separate cookie jar per user
        lr = login.post("/api/auth/login", json={"email": email, "password": password})
        assert lr.status_code == 200, lr.text
        return {"Authorization": f"Bearer {lr.json()['access_token']}"}, r.json()
    return _make


@pytest.fixture
def seed_destinations():
    from app.database.connection import SessionLocal
    from scripts.seed_destinations import seed
    with SessionLocal() as db:
        seed(db)
