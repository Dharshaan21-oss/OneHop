from datetime import date
from decimal import Decimal

import pytest

from app.database.compat import destination_metadata_available
from app.services.recommendation.engine import Facts, History, Prefs, explain, rank, score_destination
from tests.helpers import mk_trip

needs_meta = pytest.mark.skipif(not destination_metadata_available(), reason="optional migration 0002 not applied to this test database")


def F(id="g", name="Goa", cat="Beaches", country="India", budget=18000, pop=90.0, rating=None, **kw):
    return Facts(id, name, cat, country, name.lower(), Decimal(budget) if budget is not None else None, pop, rating, **kw)


# ---------------------------------------------------------------- engine (pure, no database)
def test_budget_is_total_divided_by_travellers():
    f = F(budget=18000)
    solo = score_destination(f, Prefs(categories=["Beaches"], budget_total=20000, travellers=1), History())
    four = score_destination(f, Prefs(categories=["Beaches"], budget_total=20000, travellers=4), History())    # 5,000 each
    assert solo.excluded is None and solo.breakdown["budget"] == 20
    assert four.excluded and "per person" in four.excluded


def test_hard_constraints_remove_with_a_reason_and_strict_can_be_turned_off():
    pricey = F(budget=65000, name="Bali")
    p = Prefs(categories=["Beaches"], budget_total=15000)
    assert "well above" in score_destination(pricey, p, History()).excluded
    relaxed = score_destination(pricey, Prefs(categories=["Beaches"], budget_total=15000, strict_budget=False), History())
    assert relaxed.excluded is None and relaxed.warnings
    assert "not in Japan" in score_destination(F(), Prefs(country="Japan"), History()).excluded.replace("it is ", "")
    assert score_destination(F(rating=3.0), Prefs(min_rating=4.0), History()).excluded
    assert score_destination(F(rating=None), Prefs(min_rating=4.0), History()).excluded is None      # unrated cannot be judged


def test_missing_data_neither_rewards_nor_punishes():
    bare = score_destination(F(budget=None), Prefs(categories=["Beaches"], budget_total=5000), History())
    assert "budget" not in bare.breakdown and bare.excluded is None                     # no destination budget: signal skipped
    assert score_destination(F(), Prefs(categories=["Beaches"]), History()).score > 70  # score is a % of what could be earned


@pytest.mark.parametrize("start,end,expected", [
    (date(2027, 1, 10), date(2027, 1, 15), 10),      # January: good month, 6 days: inside 3-7
    (date(2027, 7, 1), date(2027, 7, 6), 0),         # July: outside best months
])
def test_season_signal(start, end, expected):
    f = F(min_days=3, max_days=7, best_months=[11, 12, 1, 2, 3], tags=["beaches"])
    s = score_destination(f, Prefs(categories=["Beaches"], start=start, end=end), History())
    assert s.breakdown["season"] == expected and (expected == 0) == any("best months" in w for w in s.warnings)


def test_duration_signal_short_long_and_fit():
    f = F(min_days=5, max_days=8, best_months=[1])
    d = lambda n: score_destination(f, Prefs(categories=["Beaches"], start=date(2027, 1, 1), end=date(2027, 1, n)), History())
    assert d(6).breakdown["duration"] == 10 and "6-day" in " ".join(d(6).reasons)
    short, long_ = d(2), d(20)
    assert 0 < short.breakdown["duration"] < 10 and any("usually needs 5+" in w for w in short.warnings)
    assert long_.breakdown["duration"] == 0 and any("longer than the usual 8" in w for w in long_.warnings)


def test_history_bonus_and_visited_penalty():
    base = score_destination(F(), Prefs(categories=["Beaches"]), History()).score
    liked = score_destination(F(), Prefs(categories=["Beaches"]), History(saved_categories={"beaches"}, past_categories={"beaches"})).score
    visited = score_destination(F(id="g"), Prefs(categories=["Beaches"]), History(visited_ids={"g"}))
    assert liked == min(100, base + 8) and visited.score < base * 0.7 and "already travelled" in visited.warnings[0]
    planned = score_destination(F(id="g"), Prefs(categories=["Beaches"]), History(planned_ids={"g"}))
    assert "already have a trip planned" in planned.warnings[0]


def test_no_preferences_ranks_by_popularity_and_says_so():
    ranked = rank([F("a", "A", pop=50.0), F("b", "B", pop=95.0)], Prefs(), History())
    assert [f.id for f, _ in ranked] == ["b", "a"] and "ranked by popularity" in ranked[0][1].reasons[0]


def test_weak_matches_are_dropped_when_preferences_exist():
    s = score_destination(F(cat="Cities", pop=10.0), Prefs(categories=["Beaches"], styles=["adventure"]), History())
    assert s.excluded == "it is not a strong match for your preferences"


def test_explanation_wording():
    assert explain(["a"]) == "Recommended because a."
    assert explain(["a", "b", "c"], ["x"]) == "Recommended because a, b and c. Note: x."
    assert explain([]).startswith("Not a strong match")


# ---------------------------------------------------------------- through the API
def test_empty_result_has_message_and_is_stored(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    r = client.post("/api/recommendations", json={"categories": ["Beaches"], "budget": 100}, headers=a).json()
    assert r["results"] == [] and "No destination matches" in r["message"] and r["excluded_count"] > 0
    assert client.get("/api/recommendations/history", headers=a).json()[0]["result_count"] == 0


def test_travellers_country_and_rating_filters_via_api(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    body = {"categories": ["Beaches", "Mountains", "Cities", "Nature"], "budget": 200000}
    assert {x["destination"]["country"] for x in client.post("/api/recommendations", json={**body, "country": "India"}, headers=a).json()["results"]} == {"India"}
    solo = client.post("/api/recommendations", json=body, headers=a).json()
    group = client.post("/api/recommendations", json={**body, "travellers": 10}, headers=a).json()      # 20,000 each
    assert "tokyo" in {x["destination"]["slug"] for x in solo["results"]} and "tokyo" not in {x["destination"]["slug"] for x in group["results"]}
    assert client.post("/api/recommendations", json={"start_date": "2027-02-10", "end_date": "2027-02-01"}, headers=a).status_code == 422


def test_previous_trips_influence_ranking(client, make_user, seed_destinations):
    from datetime import timedelta
    a, _ = make_user("Asha")
    dests = client.get("/api/destinations?page_size=100").json()["items"]
    goa = next(d for d in dests if d["slug"] == "goa")
    past = date.today() - timedelta(days=60)
    mk_trip(client, a, destination_name="Goa", destination_id=goa["id"], start_date=past.isoformat(), end_date=(past + timedelta(days=4)).isoformat())
    r = client.post("/api/recommendations", json={"categories": ["Beaches"]}, headers=a).json()
    by = {x["destination"]["slug"]: x for x in r["results"]}
    assert "already travelled" in by["goa"]["explanation"] and by["goa"]["score"] < by["pondicherry"]["score"]
    assert "matches the kind of trips you have taken" in by["pondicherry"]["explanation"]


def test_run_retrieval_is_private(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    run = client.post("/api/recommendations", json={"categories": ["Beaches"]}, headers=a).json()
    assert client.get(f"/api/recommendations/runs/{run['run_id']}", headers=a).json()["results"][0]["destination"]["slug"] == run["results"][0]["destination"]["slug"]
    assert client.get(f"/api/recommendations/runs/{run['run_id']}", headers=b).status_code == 404


@needs_meta
def test_season_and_duration_through_the_api_when_metadata_exists(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    req = {"categories": ["Beaches"], "start_date": "2027-01-10", "end_date": "2027-01-15"}
    jan = {x["destination"]["slug"]: x for x in client.post("/api/recommendations", json=req, headers=a).json()["results"]}
    assert jan["goa"]["breakdown"]["season"] == 10 and jan["goa"]["breakdown"]["duration"] == 10
    jul = {x["destination"]["slug"]: x for x in client.post("/api/recommendations", json={**req, "start_date": "2027-07-10", "end_date": "2027-07-15"}, headers=a).json()["results"]}
    assert jul["goa"]["breakdown"]["season"] == 0 and any("best months" in w for w in jul["goa"]["warnings"])
    assert client.get("/api/destinations/goa").json()["best_months"] == [11, 12, 1, 2, 3]


@needs_meta
def test_activities_match_tags_when_metadata_exists(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    r = client.post("/api/recommendations", json={"activities": ["rafting", "yoga"]}, headers=a).json()
    assert r["results"][0]["destination"]["slug"] == "rishikesh" and r["results"][0]["breakdown"]["activities"] == 10


def test_runs_without_metadata_still_work_and_say_so(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    r = client.post("/api/recommendations", json={"categories": ["Beaches"]}, headers=a).json()
    assert r["input_preferences"]["metadata_used"] is destination_metadata_available() and r["results"]
