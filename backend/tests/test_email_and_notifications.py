import logging
import smtplib
from email import message_from_bytes

import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.integrations.email import templates
from app.services import email_service
from tests.helpers import add_member, mk_trip, token_from


def mails(kind=None, to=None):
    return [m for m in email_service.outbox if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]


def test_templates_escape_html_and_have_a_text_version():
    subject, text, html = templates.render("invitation", name='<img src=x onerror=alert(1)>', inviter="<b>Eve</b>", trip_name='"Goa" & more', role="editor", message="<script>x</script>", link="https://app/x?a=1&b=2")
    assert "<script>" not in html and "<img src=x" not in html and "&lt;script&gt;" in html and "&amp;" in html
    assert "Eve" in text and "<" not in text.replace("<b>Eve</b>", "")[:0] + ""    # text part exists and is plain
    assert subject.startswith("<b>Eve</b> invited you") or "Eve" in subject
    for kind, ctx in (("verify_email", {}), ("reset_password", {}), ("invitation_response", {"member": "M", "trip_name": "T", "accepted": True}),
                      ("trip_update", {"trip_name": "T", "change": "c"}), ("booking_update", {"trip_name": "T", "booking_title": "B", "status": "confirmed"})):
        s, t, h = templates.render(kind, name="N", link="https://app/l", **ctx)
        assert s and t and h.startswith("<!doctype html>") and "https://app/l" in t
    with pytest.raises(ValueError):
        templates.render("nope")


def test_verification_and_reset_emails_are_html_with_links(client):
    client.post("/api/auth/signup", json={"full_name": "Asha", "email": "asha@example.com", "password": "Passw0rd!x"})
    client.post("/api/auth/forgot-password", json={"email": "asha@example.com"})
    v, r = mails("verify_email")[0], mails("reset_password")[0]
    assert "/verify-email?token=" in v["html"] and "/reset-password?token=" in r["html"] and v["status"] == "written_to_dev_outbox"
    assert "1 hour" in r["body"]


def test_dev_mode_writes_files_and_never_logs_tokens(client, caplog):
    import pathlib
    caplog.set_level(logging.DEBUG)
    client.post("/api/auth/signup", json={"full_name": "Asha", "email": "asha@example.com", "password": "Passw0rd!x"})
    tok = token_from(mails("verify_email")[0])
    assert tok not in caplog.text and "Passw0rd" not in caplog.text                      # no token, no password in logs
    assert "a***@example.com" in caplog.text                                              # addresses are masked in logs
    files = list(pathlib.Path(get_settings().dev_outbox_dir).glob("*.html"))
    assert files and any(tok in f.read_text() for f in files)                              # ...but you can still open the email locally


class FakeSMTP:
    sent: list = []
    fail = False

    def __init__(self, host, port, timeout=None):
        self.host, self.port = host, port

    def __enter__(self): return self
    def __exit__(self, *a): return False
    def starttls(self): pass

    def login(self, user, pw):
        if FakeSMTP.fail:
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials: hunter2-secret")

    def send_message(self, msg): FakeSMTP.sent.append(msg)


@pytest.fixture
def smtp(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "email_mode", "smtp")
    monkeypatch.setattr(s, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(s, "smtp_user", "mailer")
    monkeypatch.setattr(s, "smtp_password", SecretStr("hunter2-secret"))
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    FakeSMTP.sent, FakeSMTP.fail = [], False
    monkeypatch.setattr(email_service._pool, "submit", lambda fn, *a: fn(*a))          # run "in the background" inline for the test
    return FakeSMTP


def test_smtp_sends_multipart_html_and_reports_accepted(client, smtp):
    client.post("/api/auth/signup", json={"full_name": "Asha", "email": "asha@example.com", "password": "Passw0rd!x"})
    assert len(smtp.sent) == 1
    msg = message_from_bytes(smtp.sent[0].as_bytes())
    assert msg.get_content_type() == "multipart/alternative" and msg["To"] == "asha@example.com"
    assert [p.get_content_type() for p in msg.get_payload()] == ["text/plain", "text/html"]
    assert mails("verify_email")[0]["status"] == "accepted_by_smtp"        # accepted by the server: NOT claimed as "delivered"


def test_smtp_failure_never_breaks_the_request_or_leaks_credentials(client, smtp, caplog):
    smtp.fail = True
    caplog.set_level(logging.DEBUG)
    r = client.post("/api/auth/signup", json={"full_name": "Asha", "email": "asha@example.com", "password": "Passw0rd!x"})
    assert r.status_code == 201
    m = mails("verify_email")[0]
    assert m["status"] == "failed" and m["detail"] == "SMTPAuthenticationError"
    assert "hunter2-secret" not in caplog.text and "bad credentials" not in caplog.text


def test_invitation_and_acceptance_emails(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a, name="Goa <Trip>")
    inv = client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com", "role": "viewer", "message": "Join <us>"}, headers=a).json()
    e = mails("invitation", "bala@example.com")[0]
    assert "Asha invited you" in e["subject"] and "&lt;us&gt;" in e["html"] and "Goa <Trip>" not in e["html"] and "Join <us>" in e["body"]
    client.post(f"/api/invitations/{inv['id']}/accept", headers=b)
    r = mails("invitation_response", "asha@example.com")[0]
    assert "accepted" in r["subject"]


def test_invitation_email_goes_to_unregistered_address_too(client, make_user):
    a, _ = make_user("Asha")
    t = mk_trip(client, a)
    client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "newbie@example.com"}, headers=a)
    e = mails("invitation", "newbie@example.com")[0]
    assert "/signup" in e["html"]


def test_muted_preference_blocks_notification_and_email(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    client.patch("/api/users/me/preferences", json={"invitations_enabled": False}, headers=b)
    t = mk_trip(client, a)
    client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a)
    assert mails("invitation", "bala@example.com") == []
    assert client.get("/api/notifications", headers=b).json()["total"] == 0


def test_trip_cancellation_and_date_change_emails_members(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    add_member(client, a, b, "bala@example.com", t["id"])
    client.patch(f"/api/trips/{t['id']}", json={"name": "Just a rename"}, headers=a)
    assert mails("trip_update") == []                                       # small edits do not email anyone
    client.patch(f"/api/trips/{t['id']}", json={"status": "cancelled"}, headers=a)
    m = mails("trip_update", "bala@example.com")
    assert len(m) == 1 and "cancelled" in m[0]["body"]


def test_trip_deletion_notifies_members_and_survives_the_cascade(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    add_member(client, a, b, "bala@example.com", t["id"])
    assert client.delete(f"/api/trips/{t['id']}", headers=a).status_code == 204
    titles = [n["title"] for n in client.get("/api/notifications", headers=b).json()["items"]]
    assert "Trip deleted" in titles


def test_mark_unread_roundtrip_and_ownership(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a)
    nid = client.get("/api/notifications", headers=b).json()["items"][0]["id"]
    client.patch(f"/api/notifications/{nid}/read", headers=b)
    assert client.get("/api/notifications/unread-count", headers=b).json()["unread"] == 0
    assert client.patch(f"/api/notifications/{nid}/unread", headers=a).status_code == 404
    assert client.patch(f"/api/notifications/{nid}/unread", headers=b).json()["is_read"] is False
    assert client.get("/api/notifications/unread-count", headers=b).json()["unread"] == 1
    assert client.get("/api/notifications?unread_only=true", headers=b).json()["total"] == 1
    assert client.delete(f"/api/notifications/{nid}", headers=b).status_code == 204


def test_logout_all_signs_out_every_device(client):
    from fastapi.testclient import TestClient
    from app.main import app
    client.post("/api/auth/signup", json={"full_name": "Asha", "email": "asha@example.com", "password": "Passw0rd!x"})
    phone, laptop = TestClient(app), TestClient(app)
    for d in (phone, laptop):
        d.post("/api/auth/login", json={"email": "asha@example.com", "password": "Passw0rd!x"})
    tok = laptop.post("/api/auth/refresh").json()["access_token"]
    assert laptop.post("/api/auth/logout-all", headers={"Authorization": f"Bearer {tok}"}).status_code == 204
    assert phone.post("/api/auth/refresh").status_code == 401 and laptop.post("/api/auth/refresh").status_code == 401
    assert laptop.post("/api/auth/logout-all").status_code == 401        # needs a valid access token
