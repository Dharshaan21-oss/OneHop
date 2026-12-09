from datetime import date, timedelta


def trip_payload(**kw):
    d = date.today() + timedelta(days=30)
    base = {"name": "Goa Summer Trip", "destination_name": "Goa", "start_date": d.isoformat(),
            "end_date": (d + timedelta(days=4)).isoformat(), "total_budget": 40000}
    return {**base, **kw}


def mk_trip(client, headers, **kw):
    r = client.post("/api/trips", json=trip_payload(**kw), headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def add_member(client, owner_h, member_h, member_email, trip_id, role="editor"):
    """Owner invites, member accepts. Returns the member row."""
    inv = client.post(f"/api/trips/{trip_id}/members/invite", json={"email": member_email, "role": role}, headers=owner_h)
    assert inv.status_code == 201, inv.text
    acc = client.post(f"/api/invitations/{inv.json()['id']}/accept", headers=member_h)
    assert acc.status_code == 200, acc.text
    return acc.json()


import re


def token_from(mail: dict) -> str:
    """Pulls the one-time token out of the link inside an email body."""
    return re.search(r"token=([A-Za-z0-9_-]+)", mail["body"]).group(1)
