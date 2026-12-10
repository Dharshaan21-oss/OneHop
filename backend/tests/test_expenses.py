from decimal import Decimal

from tests.helpers import add_member, mk_trip


def setup_trip(client, make_user):
    a, au = make_user("Asha")
    b, bu = make_user("Bala")
    c, cu = make_user("Chitra")
    t = mk_trip(client, a)
    add_member(client, a, b, "bala@example.com", t["id"])
    add_member(client, a, c, "chitra@example.com", t["id"], "viewer")
    return t["id"], (a, au), (b, bu), (c, cu)


def exp(client, h, tid, **kw):
    body = {"title": "Dinner", "category": "Food", "amount": 100, **kw}
    return client.post(f"/api/trips/{tid}/expenses", json=body, headers=h)


def test_equal_split_cents_always_sum_exactly(client, make_user):
    tid, (a, _), (b, _), (c, _) = setup_trip(client, make_user)
    r = exp(client, a, tid, amount="100.00")
    assert r.status_code == 201
    shares = sorted(s["share_amount"] for s in r.json()["splits"])
    assert shares == [33.33, 33.33, 33.34] and round(sum(shares), 2) == 100.00


def test_spec_example_three_friends_3000(client, make_user):
    tid, (a, au), (b, bu), (c, cu) = setup_trip(client, make_user)
    client.patch(f"/api/trips/{tid}/members/{[m for m in client.get(f'/api/trips/{tid}/members', headers=a).json() if m['email']=='chitra@example.com'][0]['id']}", json={"role": "editor"}, headers=a)
    assert exp(client, a, tid, title="Hotel", amount=2000).status_code == 201   # A pays 2000
    assert exp(client, b, tid, title="Food", amount=1000).status_code == 201    # B pays 1000
    s = client.get(f"/api/trips/{tid}/expenses/summary", headers=a).json()
    net = {x["full_name"]: x["net_balance"] for x in s["balances"]}
    paid = {x["full_name"]: x["total_paid"] for x in s["balances"]}
    share = {x["full_name"]: x["total_share"] for x in s["balances"]}
    assert paid == {"Asha": 2000, "Bala": 1000, "Chitra": 0}
    assert all(abs(v - 1000) < 0.02 for v in share.values())
    assert abs(net["Asha"] - 1000) < 0.02 and abs(net["Bala"]) < 0.02 and abs(net["Chitra"] + 1000) < 0.02
    assert [(t["from_name"], t["to_name"]) for t in s["suggested_settlements"]] == [("Chitra", "Asha")]   # no 1-paisa noise
    assert abs(s["suggested_settlements"][0]["amount"] - 1000) < 0.02
    assert s["total_spent"] == 3000 and s["budget_remaining"] == 37000 and not s["over_budget"]


def test_custom_split_validation(client, make_user):
    tid, (a, au), (b, bu), _ = setup_trip(client, make_user)
    ok = exp(client, a, tid, amount=100, split_type="custom", splits=[{"user_id": au["id"], "share_amount": 70}, {"user_id": bu["id"], "share_amount": 30}])
    assert ok.status_code == 201
    bad = exp(client, a, tid, amount=100, split_type="custom", splits=[{"user_id": au["id"], "share_amount": 70}, {"user_id": bu["id"], "share_amount": 20}])
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "split_mismatch"
    dup = exp(client, a, tid, amount=100, split_type="custom", splits=[{"user_id": au["id"], "share_amount": 50}, {"user_id": au["id"], "share_amount": 50}])
    assert dup.status_code == 422


def test_cannot_split_with_or_be_paid_by_outsider(client, make_user):
    tid, (a, _), _, _ = setup_trip(client, make_user)
    _, out = make_user("Outsider")
    assert exp(client, a, tid, participant_ids=[out["id"]]).status_code == 422
    assert exp(client, a, tid, paid_by=out["id"]).status_code == 422
    assert exp(client, a, tid, amount=-5).status_code == 422
    assert exp(client, a, tid, amount=0).status_code == 422


def test_viewer_cannot_add_and_stranger_cannot_read(client, make_user):
    tid, _, _, (c, _) = setup_trip(client, make_user)
    s, _ = make_user("Stranger")
    assert exp(client, c, tid).status_code == 403
    assert client.get(f"/api/trips/{tid}/expenses", headers=s).status_code == 404
    assert client.get(f"/api/trips/{tid}/expenses/summary", headers=s).status_code == 404


def test_editor_can_only_change_own_expenses_owner_any(client, make_user):
    tid, (a, _), (b, _), _ = setup_trip(client, make_user)
    owners = exp(client, a, tid, title="Owner paid").json()
    mine = exp(client, b, tid, title="Bala paid").json()
    assert client.patch(f"/api/expenses/{owners['id']}", json={"title": "x"}, headers=b).status_code == 403
    assert client.delete(f"/api/expenses/{owners['id']}", headers=b).status_code == 403
    assert client.patch(f"/api/expenses/{mine['id']}", json={"title": "Bala fixed"}, headers=b).json()["title"] == "Bala fixed"
    assert client.patch(f"/api/expenses/{mine['id']}", json={"title": "Owner override"}, headers=a).status_code == 200
    assert client.delete(f"/api/expenses/{mine['id']}", headers=a).status_code == 204


def test_changing_amount_rescales_shares_exactly(client, make_user):
    tid, (a, _), _, _ = setup_trip(client, make_user)
    e = exp(client, a, tid, amount=90).json()
    r = client.patch(f"/api/expenses/{e['id']}", json={"amount": "100.01"}, headers=a).json()
    assert r["amount"] == 100.01 and round(sum(s["share_amount"] for s in r["splits"]), 2) == 100.01


def test_replace_splits_endpoint(client, make_user):
    tid, (a, au), (b, bu), _ = setup_trip(client, make_user)
    e = exp(client, a, tid, amount=100).json()
    r = client.post(f"/api/expenses/{e['id']}/splits", json={"split_type": "equal", "participant_ids": [au["id"], bu["id"]]}, headers=a)
    assert r.status_code == 200 and sorted(s["share_amount"] for s in r.json()["splits"]) == [50, 50]
    assert len(client.get(f"/api/expenses/{e['id']}/splits", headers=b).json()) == 2


def test_settlement_rules_and_balances(client, make_user):
    tid, (a, au), (b, bu), _ = setup_trip(client, make_user)
    e = exp(client, a, tid, amount=100, participant_ids=[au["id"], bu["id"]]).json()
    split_b = next(s for s in e["splits"] if s["user_id"] == bu["id"])
    split_a = next(s for s in e["splits"] if s["user_id"] == au["id"])
    assert split_a["is_settled"] and not split_b["is_settled"]                      # payer's own share auto-settled
    assert client.post(f"/api/expense-splits/{split_b['id']}/settle", headers=b).status_code == 403  # debtor can't self-settle
    s = client.get(f"/api/trips/{tid}/expenses/summary", headers=a).json()
    assert {x["full_name"]: x["net_balance"] for x in s["balances"]}["Bala"] == -50
    r = client.post(f"/api/expense-splits/{split_b['id']}/settle", headers=a)
    assert r.status_code == 200 and next(x for x in r.json()["splits"] if x["user_id"] == bu["id"])["is_settled"]
    s = client.get(f"/api/trips/{tid}/expenses/summary", headers=a).json()
    assert all(x["net_balance"] == 0 for x in s["balances"]) and s["suggested_settlements"] == []
    assert client.post(f"/api/expenses/{e['id']}/splits", json={"split_type": "equal"}, headers=a).status_code == 409  # can't rewrite settled history
    assert client.patch(f"/api/expense-splits/{split_b['id']}", json={"is_settled": False}, headers=a).status_code == 200
    assert client.post(f"/api/expense-splits/{split_a['id']}/settle", headers=a).status_code == 422


def test_filters_and_budget_comparison(client, make_user):
    tid, (a, _), _, _ = setup_trip(client, make_user)
    exp(client, a, tid, category="Food", amount=500)
    exp(client, a, tid, category="Transport", amount=45000)
    assert len(client.get(f"/api/trips/{tid}/expenses?category=Food", headers=a).json()) == 1
    s = client.get(f"/api/trips/{tid}/expenses/summary", headers=a).json()
    assert s["over_budget"] and s["budget_remaining"] == -5500 and s["by_category"] == {"Food": 500, "Transport": 45000}


def test_allocate_unit():
    from app.services.money import allocate
    for total, n in ((Decimal("0.01"), 3), (Decimal("100"), 7), (Decimal("1000.00"), 3)):
        parts = allocate(total, [Decimal(1)] * n)
        assert sum(parts) == total and max(parts) - min(parts) <= Decimal("0.01")
