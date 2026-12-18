from datetime import date, timedelta

from tests.helpers import token_from, add_member, mk_trip, trip_payload


def test_create_and_list_own_trips(client, make_user):
    h, _ = make_user("Asha")
    t = mk_trip(client, h)
    assert t["my_role"] == "owner" and t["member_count"] == 1 and t["status"] == "upcoming"
    lst = client.get("/api/trips", headers=h).json()
    assert [x["id"] for x in lst] == [t["id"]]


def test_invalid_dates_rejected(client, make_user):
    h, _ = make_user("Asha")
    d = date.today()
    r = client.post("/api/trips", json=trip_payload(start_date=d.isoformat(), end_date=(d - timedelta(days=1)).isoformat()), headers=h)
    assert r.status_code == 422


def test_status_follows_dates_and_filter(client, make_user):
    h, _ = make_user("Asha")
    today = date.today()
    mk_trip(client, h, name="Past", start_date=(today - timedelta(days=10)).isoformat(), end_date=(today - timedelta(days=5)).isoformat())
    mk_trip(client, h, name="Now", start_date=(today - timedelta(days=1)).isoformat(), end_date=(today + timedelta(days=2)).isoformat())
    mk_trip(client, h, name="Soon")
    for status, name in (("completed", "Past"), ("ongoing", "Now"), ("upcoming", "Soon")):
        res = client.get(f"/api/trips?status={status}", headers=h).json()
        assert [t["name"] for t in res] == [name]


def test_update_and_cancel(client, make_user, seed_destinations):
    h, _ = make_user("Asha")
    t = mk_trip(client, h)

    r = client.patch(
        f"/api/trips/{t['id']}",
        json={"name": "Goa 2.0", "total_budget": 55000},
        headers=h,
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Goa 2.0"
    assert r.json()["total_budget"] == 55000

    # Link a seeded destination to the trip.
    destination = client.get("/api/destinations/ooty").json()
    linked = client.patch(
        f"/api/trips/{t['id']}",
        json={"destination_id": destination["id"]},
        headers=h,
    )
    assert linked.status_code == 200
    assert linked.json()["destination_id"] == destination["id"]
    assert linked.json()["destination_name"] == destination["name"]
    assert linked.json()["destination_country"] == destination["country"]
    assert linked.json()["cover_image_url"] == destination["image_url"]

    # An invalid destination must be rejected.
    invalid = client.patch(
        f"/api/trips/{t['id']}",
        json={"destination_id": "00000000-0000-0000-0000-000000000000"},
        headers=h,
    )
    assert invalid.status_code == 404

    # Existing destination remains unchanged when omitted.
    unchanged = client.patch(
        f"/api/trips/{t['id']}",
        json={"total_budget": 60000},
        headers=h,
    )
    assert unchanged.status_code == 200
    assert unchanged.json()["destination_id"] == destination["id"]

    assert client.patch(
        f"/api/trips/{t['id']}",
        json={"status": "cancelled"},
        headers=h,
    ).json()["status"] == "cancelled"

    assert len(client.get(
        "/api/trips?status=cancelled", headers=h
    ).json()) == 1


def test_stranger_cannot_see_or_touch_trip(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    assert client.get("/api/trips", headers=b).json() == []
    for method, url, kw in (("get", f"/api/trips/{t['id']}", {}), ("patch", f"/api/trips/{t['id']}", {"json": {"name": "x"}}),
                            ("delete", f"/api/trips/{t['id']}", {}), ("get", f"/api/trips/{t['id']}/itinerary", {}),
                            ("get", f"/api/trips/{t['id']}/members", {}), ("get", f"/api/trips/{t['id']}/expenses", {})):
        assert getattr(client, method)(url, headers=b, **kw).status_code == 404, url


def test_invite_accept_flow_grants_access_only_after_accept(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    inv = client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com", "role": "editor", "message": "Join us!"}, headers=a)
    assert inv.status_code == 201 and inv.json()["invitation_status"] == "pending"
    assert client.get(f"/api/trips/{t['id']}", headers=b).status_code == 404  # pending => no access
    mine = client.get("/api/invitations", headers=b).json()
    assert len(mine) == 1 and mine[0]["trip_name"] == "Goa Summer Trip" and mine[0]["invited_by_name"] == "Asha"
    assert client.get("/api/notifications", headers=b).json()["items"][0]["category"] == "invitations"
    assert client.post(f"/api/invitations/{inv.json()['id']}/accept", headers=b).status_code == 200
    assert client.get(f"/api/trips/{t['id']}", headers=b).json()["my_role"] == "editor"
    assert client.get(f"/api/trips/{t['id']}", headers=a).json()["member_count"] == 2
    assert any(n["title"] == "Invitation accepted" for n in client.get("/api/notifications", headers=a).json()["items"])


def test_decline_blocks_access_and_allows_reinvite(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    inv = client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a).json()
    assert client.post(f"/api/invitations/{inv['id']}/decline", headers=b).json()["invitation_status"] == "declined"
    assert client.get(f"/api/trips/{t['id']}", headers=b).status_code == 404
    assert client.post(f"/api/invitations/{inv['id']}/accept", headers=b).status_code == 404  # no longer pending
    again = client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com", "role": "viewer"}, headers=a)
    assert again.status_code == 201 and again.json()["invitation_status"] == "pending"


def test_duplicate_invite_and_non_owner_invite_blocked(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    make_user("Chitra")
    t = mk_trip(client, a)
    assert client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a).status_code == 201
    assert client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a).status_code == 409
    add = client.get("/api/invitations", headers=b).json()[0]["id"]
    client.post(f"/api/invitations/{add}/accept", headers=b)
    assert client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "chitra@example.com"}, headers=b).status_code == 403  # editor can't invite


def test_user_cannot_accept_someone_elses_invitation(client, make_user):
    a, _ = make_user("Asha")
    make_user("Bala")
    c, _ = make_user("Chitra")
    t = mk_trip(client, a)
    inv = client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a).json()
    assert client.post(f"/api/invitations/{inv['id']}/accept", headers=c).status_code == 404


def test_invite_unregistered_email_attaches_after_verification(client):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services import email_service
    owner = TestClient(app)
    owner.post("/api/auth/signup", json={"full_name": "Asha", "email": "asha@example.com", "password": "Passw0rd!x"})
    h = {"Authorization": "Bearer " + owner.post("/api/auth/login", json={"email": "asha@example.com", "password": "Passw0rd!x"}).json()["access_token"]}
    t = mk_trip(owner, h)
    r = owner.post(f"/api/trips/{t['id']}/members/invite", json={"email": "newbie@example.com"}, headers=h)
    assert r.status_code == 201 and r.json()["user_id"] is None
    n = TestClient(app)
    n.post("/api/auth/signup", json={"full_name": "Newbie", "email": "newbie@example.com", "password": "Passw0rd!x"})
    nh = {"Authorization": "Bearer " + n.post("/api/auth/login", json={"email": "newbie@example.com", "password": "Passw0rd!x"}).json()["access_token"]}
    assert n.get("/api/invitations", headers=nh).json() == []  # unverified: not attached yet
    token = token_from(next(m for m in email_service.outbox if m["to"] == "newbie@example.com" and "Verify" in m["subject"]))
    assert n.post("/api/auth/verify-email", json={"token": token}).status_code == 204
    assert len(n.get("/api/invitations", headers=nh).json()) == 1


def test_role_change_and_removal(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    m = add_member(client, a, b, "bala@example.com", t["id"], "editor")
    assert client.patch(f"/api/trips/{t['id']}/members/{m['id']}", json={"role": "viewer"}, headers=b).status_code == 403
    assert client.patch(f"/api/trips/{t['id']}/members/{m['id']}", json={"role": "viewer"}, headers=a).json()["role"] == "viewer"
    owner_row = next(x for x in client.get(f"/api/trips/{t['id']}/members", headers=a).json() if x["role"] == "owner")
    assert client.delete(f"/api/trips/{t['id']}/members/{owner_row['id']}", headers=a).status_code == 403
    assert client.delete(f"/api/trips/{t['id']}/members/{m['id']}", headers=a).status_code == 204
    assert client.get(f"/api/trips/{t['id']}", headers=b).status_code == 404
    assert any(x["invitation_status"] == "removed" for x in client.get(f"/api/trips/{t['id']}/members?include_inactive=true", headers=a).json())


def test_member_can_leave_trip(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    m = add_member(client, a, b, "bala@example.com", t["id"])
    assert client.delete(f"/api/trips/{t['id']}/members/{m['id']}", headers=b).status_code == 204
    assert client.get(f"/api/trips/{t['id']}", headers=b).status_code == 404


def test_viewer_cannot_edit_editor_can(client, make_user):
    a, _ = make_user("Asha")
    v, _ = make_user("Veena")
    e, _ = make_user("Esha")
    t = mk_trip(client, a)
    add_member(client, a, v, "veena@example.com", t["id"], "viewer")
    add_member(client, a, e, "esha@example.com", t["id"], "editor")
    item = {"day_number": 1, "title": "Baga Beach", "start_time": "11:00", "end_time": "13:00", "estimated_cost": 500}
    assert client.post(f"/api/trips/{t['id']}/itinerary", json=item, headers=v).status_code == 403
    assert client.patch(f"/api/trips/{t['id']}", json={"name": "hack"}, headers=v).status_code == 403
    created = client.post(f"/api/trips/{t['id']}/itinerary", json=item, headers=e)
    assert created.status_code == 201
    assert client.get(f"/api/trips/{t['id']}/itinerary", headers=v).status_code == 200  # viewer can read
    assert client.patch(f"/api/itinerary/{created.json()['id']}", json={"title": "x"}, headers=v).status_code == 403
    assert client.delete(f"/api/itinerary/{created.json()['id']}", headers=v).status_code == 403
    # the owner sees the editor's change (shared data in PostgreSQL) and got notified
    assert client.get(f"/api/trips/{t['id']}/itinerary", headers=a).json()[0]["title"] == "Baga Beach"
    assert any(n["title"] == "Itinerary updated" for n in client.get("/api/notifications", headers=a).json()["items"])
    assert client.patch(f"/api/trips/{t['id']}", json={"status": "cancelled"}, headers=e).status_code == 403  # owner only
    assert client.delete(f"/api/trips/{t['id']}", headers=e).status_code == 403


def test_itinerary_crud_ordering_and_reorder(client, make_user):
    a, _ = make_user("Asha")
    t = mk_trip(client, a)
    ids = []
    for title in ("A", "B", "C"):
        r = client.post(f"/api/trips/{t['id']}/itinerary", json={"day_number": 1, "title": title}, headers=a)
        ids.append(r.json()["id"])
    assert [i["title"] for i in client.get(f"/api/trips/{t['id']}/itinerary", headers=a).json()] == ["A", "B", "C"]
    rr = client.patch(f"/api/trips/{t['id']}/itinerary/reorder", headers=a,
                      json={"items": [{"id": ids[2], "day_number": 1, "display_order": 0}, {"id": ids[0], "day_number": 2, "display_order": 0}, {"id": ids[1], "day_number": 1, "display_order": 1}]})
    assert [(i["title"], i["day_number"]) for i in rr.json()] == [("C", 1), ("B", 1), ("A", 2)]
    assert client.patch(f"/api/itinerary/{ids[0]}", json={"title": "A2", "estimated_cost": 250}, headers=a).json()["title"] == "A2"
    assert client.post(f"/api/trips/{t['id']}/itinerary", json={"day_number": 1, "title": "bad", "start_time": "12:00", "end_time": "11:00"}, headers=a).status_code == 422
    assert client.delete(f"/api/itinerary/{ids[0]}", headers=a).status_code == 204
    assert len(client.get(f"/api/trips/{t['id']}/itinerary", headers=a).json()) == 2
    other = mk_trip(client, a, name="Other")
    foreign = client.post(f"/api/trips/{other['id']}/itinerary", json={"day_number": 1, "title": "Z"}, headers=a).json()["id"]
    assert client.patch(f"/api/trips/{t['id']}/itinerary/reorder", json={"items": [{"id": foreign, "day_number": 1, "display_order": 0}]}, headers=a).status_code == 422


def test_delete_trip_cascades(client, make_user):
    a, _ = make_user("Asha")
    t = mk_trip(client, a)
    client.post(f"/api/trips/{t['id']}/itinerary", json={"day_number": 1, "title": "x"}, headers=a)
    assert client.delete(f"/api/trips/{t['id']}", headers=a).status_code == 204
    assert client.get("/api/trips", headers=a).json() == []


def test_users_cannot_escalate_to_owner_role(client, make_user):
    owner, _ = make_user("Asha")
    member, _ = make_user("Bala")
    t = mk_trip(client, owner)

    invite = client.post(
        f"/api/trips/{t['id']}/members/invite",
        json={"email": "bala@example.com", "role": "owner"},
        headers=owner,
    )
    assert invite.status_code == 422

    m = add_member(client, owner, member, "bala@example.com", t["id"], "editor")

    escalation = client.patch(
        f"/api/trips/{t['id']}/members/{m['id']}",
        json={"role": "owner"},
        headers=owner,
    )
    assert escalation.status_code == 422

    members = client.get(
        f"/api/trips/{t['id']}/members",
        headers=owner,
    ).json()
    member_row = next(x for x in members if x["id"] == m["id"])
    assert member_row["role"] == "editor"
