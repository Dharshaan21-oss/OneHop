import pytest
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.main import app
from tests.helpers import add_member, mk_trip


def token_of(headers):
    return headers["Authorization"].split(" ", 1)[1]


def connect(client, headers, **kw):
    ws = client.websocket_connect("/api/ws", **kw)
    sock = ws.__enter__()
    sock.send_json({"type": "auth", "token": token_of(headers)})
    assert sock.receive_json() == {"type": "auth.ok"}
    return ws, sock


def wait_for(sock, type_, limit=6):
    """Returns the next event of this type, skipping unrelated ones (e.g. notification.created) that arrive in between."""
    for _ in range(limit):
        ev = sock.receive_json()
        if ev["type"] == type_:
            return ev
    raise AssertionError(f"no {type_} event arrived")


def subscribe(sock, trip_id):
    sock.send_json({"type": "subscribe", "trip_id": trip_id})
    return sock.receive_json()


def test_member_gets_live_update_when_another_member_edits(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    add_member(client, a, b, "bala@example.com", t["id"])
    ws, sock = connect(client, a)
    try:
        assert subscribe(sock, t["id"])["type"] == "subscribed"
        r = client.post(f"/api/trips/{t['id']}/itinerary", json={"day_number": 1, "title": "Baga"}, headers=b)
        assert r.status_code == 201
        ev = wait_for(sock, "itinerary.changed")
        assert ev["trip_id"] == t["id"] and "Baga" not in str(ev)  # tiny event, no data leaked
        client.post(f"/api/trips/{t['id']}/expenses", json={"title": "x", "category": "Food", "amount": 10}, headers=b)
        wait_for(sock, "expense.changed")
        client.patch(f"/api/trips/{t['id']}", json={"name": "Renamed"}, headers=b)
        wait_for(sock, "trip.updated")
    finally:
        ws.__exit__(None, None, None)


def test_non_member_cannot_subscribe(client, make_user):
    a, _ = make_user("Asha")
    s, _ = make_user("Stranger")
    t = mk_trip(client, a)
    ws, sock = connect(client, s)
    try:
        assert subscribe(sock, t["id"]) == {"type": "error", "code": "forbidden", "trip_id": t["id"]}
        client.post(f"/api/trips/{t['id']}/itinerary", json={"day_number": 1, "title": "x"}, headers=a)
        sock.send_json({"type": "ping"})
        assert sock.receive_json() == {"type": "pong"}                      # nothing else was queued for the stranger
    finally:
        ws.__exit__(None, None, None)


def test_pending_invitee_cannot_subscribe_until_accepted(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    inv = client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a).json()
    ws, sock = connect(client, b)
    try:
        assert subscribe(sock, t["id"])["type"] == "error"
        client.post(f"/api/invitations/{inv['id']}/accept", headers=b)
        assert subscribe(sock, t["id"])["type"] == "subscribed"
    finally:
        ws.__exit__(None, None, None)


def test_removed_member_stops_receiving_events(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    m = add_member(client, a, b, "bala@example.com", t["id"])
    ws, sock = connect(client, b)
    try:
        assert subscribe(sock, t["id"])["type"] == "subscribed"
        client.delete(f"/api/trips/{t['id']}/members/{m['id']}", headers=a)
        sock.send_json({"type": "ping"})
        got = [sock.receive_json()["type"]]
        while got[-1] != "pong":
            got.append(sock.receive_json()["type"])
        client.post(f"/api/trips/{t['id']}/itinerary", json={"day_number": 1, "title": "after removal"}, headers=a)
        sock.send_json({"type": "ping"})
        assert sock.receive_json() == {"type": "pong"}                      # no itinerary.changed reached the removed member
    finally:
        ws.__exit__(None, None, None)


def test_live_notification_on_own_channel(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    ws, sock = connect(client, b)
    try:
        client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a)
        kinds = {sock.receive_json()["type"], sock.receive_json()["type"]}
        assert kinds == {"notification.created", "invitation.created"}
    finally:
        ws.__exit__(None, None, None)


def test_bad_token_and_missing_auth_are_closed(client):
    with client.websocket_connect("/api/ws") as sock:
        sock.send_json({"type": "auth", "token": "not-a-jwt"})
        with pytest.raises(WebSocketDisconnect) as e:
            sock.receive_json()
        assert e.value.code == 4401
    with client.websocket_connect("/api/ws") as sock:
        sock.send_json({"type": "subscribe", "trip_id": "x"})            # first message must be auth
        with pytest.raises(WebSocketDisconnect) as e:
            sock.receive_json()
        assert e.value.code == 4401


def test_silent_connection_is_dropped(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "ws_auth_timeout_seconds", 0.2)
    with client.websocket_connect("/api/ws") as sock:
        with pytest.raises(WebSocketDisconnect) as e:
            sock.receive_json()
        assert e.value.code == 4401


def test_foreign_origin_is_refused(client):
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect("/api/ws", headers={"origin": "http://evil.example"}) as sock:
            sock.receive_json()
    assert e.value.code == 1008


def test_connection_limit_per_user(client, make_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "ws_max_connections_per_user", 2)
    a, _ = make_user("Asha")
    opened = [connect(client, a) for _ in range(2)]
    try:
        with client.websocket_connect("/api/ws") as sock:
            sock.send_json({"type": "auth", "token": token_of(a)})
            with pytest.raises(WebSocketDisconnect) as e:
                sock.receive_json()
            assert e.value.code == 4429
    finally:
        for ws, _ in opened:
            ws.__exit__(None, None, None)


def test_events_are_only_sent_after_commit_never_on_rollback(client, make_user):
    from app.core.events import after_commit
    from app.database.connection import SessionLocal
    fired = []
    from sqlalchemy import text
    with SessionLocal() as db:
        db.execute(text("select 1"))                       # a real transaction is open
        after_commit(db, lambda: fired.append("committed"))
        db.rollback()                                      # e.g. the request failed
        db.commit()
    assert fired == []
    with SessionLocal() as db:
        after_commit(db, lambda: fired.append("committed"))
        db.commit()
    assert fired == ["committed"]
