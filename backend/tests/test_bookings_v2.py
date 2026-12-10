from app.services import email_service
from tests.helpers import add_member, mk_trip


def booking(client, h, tid, **kw):
    r = client.post(f"/api/trips/{tid}/bookings", json={"title": "Hotel", "category": "hotel", "provider": "Booking.com", "booking_reference": "BK1", "amount": 12000, "status": "confirmed", **kw}, headers=h)
    assert r.status_code == 201, r.text
    return r.json()


def test_records_are_honestly_labelled_as_unverified(client, make_user):
    a, _ = make_user("Asha")
    t = mk_trip(client, a)
    b = booking(client, a, t["id"])
    assert b["record_type"] == "internal_record" and b["externally_verified"] is False and "Not verified" in b["confirmation_note"]
    p = client.get("/api/bookings/providers", headers=a).json()
    assert p == [{"name": "internal", "kind": "record_keeping", "supports_reservations": False, "configured": True}]


def test_provider_adapter_refuses_to_pretend():
    import pytest
    from app.integrations.bookings.base import PROVIDERS, ProviderNotConfigured
    with pytest.raises(ProviderNotConfigured):
        PROVIDERS["internal"].create_reservation(hotel="x")
    with pytest.raises(ProviderNotConfigured):
        PROVIDERS["internal"].cancel_reservation("BK1")


def test_cancel_marks_record_cancelled_emails_members_and_keeps_history(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    v, _ = make_user("Veena")
    t = mk_trip(client, a)
    add_member(client, a, b, "bala@example.com", t["id"])
    add_member(client, a, v, "veena@example.com", t["id"], "viewer")
    bk = booking(client, a, t["id"])
    assert client.post(f"/api/bookings/{bk['id']}/cancel", headers=v).status_code == 403
    r = client.post(f"/api/bookings/{bk['id']}/cancel", headers=b)
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert client.post(f"/api/bookings/{bk['id']}/cancel", headers=a).status_code == 409
    mail = [m for m in email_service.outbox if m["kind"] == "booking_update" and m["to"] == "asha@example.com"]
    assert len(mail) == 1 and "not confirmation from the airline or hotel" in mail[0]["body"]
    booking(client, a, t["id"], title="Flight", category="flight", status="pending")
    hist = client.get(f"/api/trips/{t['id']}/bookings/history", headers=v).json()
    assert [h["title"] for h in hist] == ["Flight", "Hotel"] and hist[1]["status"] == "cancelled" and hist[1]["created_at"] and hist[1]["updated_at"]


def test_only_status_changes_trigger_an_email(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    add_member(client, a, b, "bala@example.com", t["id"])
    bk = booking(client, a, t["id"])
    client.patch(f"/api/bookings/{bk['id']}", json={"notes": "window seat"}, headers=a)
    assert [m for m in email_service.outbox if m["kind"] == "booking_update"] == []
    client.patch(f"/api/bookings/{bk['id']}", json={"status": "completed"}, headers=a)
    assert len([m for m in email_service.outbox if m["kind"] == "booking_update"]) == 1


def test_cancel_other_trips_booking_is_404(client, make_user):
    a, _ = make_user("Asha")
    s, _ = make_user("Stranger")
    t = mk_trip(client, a)
    bk = booking(client, a, t["id"])
    assert client.post(f"/api/bookings/{bk['id']}/cancel", headers=s).status_code == 404
    assert client.get(f"/api/trips/{t['id']}/bookings/history", headers=s).status_code == 404
