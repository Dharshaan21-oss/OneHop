import httpx
import pytest

from app.main import app
from app.schemas.misc import GeocodeHit, RouteResult
from app.services import maps
from app.core.exceptions import UpstreamError
from tests.helpers import add_member, mk_trip


# ------------------------------------------------------------ saved places
def test_saved_places_private_and_persistent(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    assert client.post("/api/saved-places", json={"destination_id": "goa"}, headers=a).status_code == 201   # by slug
    assert client.post("/api/saved-places", json={"destination_id": "goa"}, headers=a).status_code == 409
    assert client.post("/api/saved-places", json={"destination_id": "nowhere"}, headers=a).status_code == 404
    assert [s["destination"]["slug"] for s in client.get("/api/saved-places", headers=a).json()] == ["goa"]
    assert client.get("/api/saved-places", headers=b).json() == []                                           # private
    assert client.delete("/api/saved-places/goa", headers=b).status_code == 404
    assert client.delete("/api/saved-places/goa", headers=a).status_code == 204
    assert client.get("/api/saved-places", headers=a).json() == []


def test_destination_filters_sort_pagination(client, seed_destinations):
    r = client.get("/api/destinations?country=India&category=Nature&sort=budget").json()
    assert [d["slug"] for d in r["items"]] == ["kodaikanal", "ooty", "munnar", "kerala"]
    assert client.get("/api/destinations?q=rafting").json()["items"][0]["slug"] == "rishikesh"
    p = client.get("/api/destinations?page=2&page_size=10").json()
    assert p["total"] == 15 and len(p["items"]) == 5
    assert "Beaches" in client.get("/api/destinations/categories").json()
    assert client.get("/api/destinations/search?q=goa").json()["total"] == 1
    assert client.get("/api/destinations/does-not-exist").status_code == 404


def test_destination_admin_only(client, make_user, seed_destinations, monkeypatch):
    from app.core.config import get_settings
    h, _ = make_user("Asha")
    payload = {"slug": "test-place", "name": "Test Place", "country": "India", "category": "Nature"}
    assert client.post("/api/destinations", json=payload, headers=h).status_code == 403
    monkeypatch.setattr(get_settings(), "admin_emails", "asha@example.com")
    assert client.post("/api/destinations", json=payload, headers=h).status_code == 201
    assert client.delete("/api/destinations/test-place", headers=h).status_code == 204
    assert client.get("/api/destinations/test-place").status_code == 404  # soft-deleted


# ------------------------------------------------------------ bookings
def test_booking_crud_validation_and_permissions(client, make_user):
    a, _ = make_user("Asha")
    v, _ = make_user("Veena")
    t = mk_trip(client, a)
    add_member(client, a, v, "veena@example.com", t["id"], "viewer")
    body = {"title": "Flight BLR-GOI", "category": "flight", "provider": "IndiGo", "booking_reference": "6E123", "amount": 14800, "status": "confirmed", "provider_url": "https://www.goindigo.in"}
    r = client.post(f"/api/trips/{t['id']}/bookings", json=body, headers=a)
    assert r.status_code == 201 and r.json()["amount"] == 14800
    bid = r.json()["id"]
    assert client.post(f"/api/trips/{t['id']}/bookings", json={**body, "provider_url": "javascript:alert(1)"}, headers=a).status_code == 422
    assert client.post(f"/api/trips/{t['id']}/bookings", json={**body, "category": "spaceship"}, headers=a).status_code == 422
    assert client.post(f"/api/trips/{t['id']}/bookings", json=body, headers=v).status_code == 403
    assert client.patch(f"/api/bookings/{bid}", json={"status": "cancelled"}, headers=v).status_code == 403
    assert len(client.get(f"/api/trips/{t['id']}/bookings?category=flight", headers=v).json()) == 1
    assert client.patch(f"/api/bookings/{bid}", json={"status": "completed"}, headers=a).json()["status"] == "completed"
    assert client.get(f"/api/trips/{t['id']}/bookings?status=confirmed", headers=a).json() == []
    assert client.delete(f"/api/bookings/{bid}", headers=a).status_code == 204


def test_booking_isolated_between_trips(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    bid = client.post(f"/api/trips/{t['id']}/bookings", json={"title": "Hotel", "category": "hotel"}, headers=a).json()["id"]
    assert client.patch(f"/api/bookings/{bid}", json={"title": "hijack"}, headers=b).status_code == 404
    assert client.delete(f"/api/bookings/{bid}", headers=b).status_code == 404


# ------------------------------------------------------------ notifications
def test_notifications_are_private_and_countable(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    client.post(f"/api/trips/{t['id']}/members/invite", json={"email": "bala@example.com"}, headers=a)
    assert client.get("/api/notifications/unread-count", headers=b).json() == {"unread": 1}
    assert client.get("/api/notifications/unread-count", headers=a).json() == {"unread": 0}
    nid = client.get("/api/notifications", headers=b).json()["items"][0]["id"]
    assert client.patch(f"/api/notifications/{nid}/read", headers=a).status_code == 404   # not yours
    assert client.delete(f"/api/notifications/{nid}", headers=a).status_code == 404
    assert client.patch(f"/api/notifications/{nid}/read", headers=b).json()["is_read"] is True
    assert client.get("/api/notifications/unread-count", headers=b).json() == {"unread": 0}
    assert client.get("/api/notifications?category=expenses", headers=b).json()["total"] == 0


def test_read_all_and_muted_categories(client, make_user):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    t = mk_trip(client, a)
    m = add_member(client, a, b, "bala@example.com", t["id"])
    client.patch("/api/users/me/preferences", json={"expense_alerts_enabled": False}, headers=b)
    client.post(f"/api/trips/{t['id']}/expenses", json={"title": "x", "category": "Food", "amount": 10}, headers=a)
    client.post(f"/api/trips/{t['id']}/itinerary", json={"day_number": 1, "title": "y"}, headers=a)
    cats = {n["category"] for n in client.get("/api/notifications", headers=b).json()["items"]}
    assert "expenses" not in cats and "trips" in cats                      # muted category is not delivered
    assert client.post("/api/notifications/read-all", headers=b).json()["updated"] >= 1
    assert client.get("/api/notifications/unread-count", headers=b).json()["unread"] == 0


def test_profile_and_preferences(client, make_user):
    a, _ = make_user("Asha")
    r = client.patch("/api/users/me", json={"phone": "+91 99999 00000", "country": "India", "bio": "hi"}, headers=a)
    assert r.json()["country"] == "India"
    assert client.patch("/api/users/me", json={"profile_image_url": "javascript:x"}, headers=a).status_code == 422
    p = client.patch("/api/users/me/preferences", json={"preferred_categories": ["Beaches"], "default_budget": 15000, "preferred_currency": "inr"}, headers=a).json()
    assert p["preferred_categories"] == ["Beaches"] and p["default_budget"] == 15000 and p["preferred_currency"] == "INR"
    assert client.get("/api/users/me/preferences", headers=a).json()["preferred_categories"] == ["Beaches"]


# ------------------------------------------------------------ recommendations
def test_recommendation_ranking_is_meaningful_and_stored(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    r = client.post("/api/recommendations", json={"categories": ["Beaches"], "travel_styles": ["relaxation"], "budget": 15000}, headers=a)
    assert r.status_code == 201
    body = r.json()
    res = body["results"]
    assert res[0]["destination"]["slug"] in ("goa", "pondicherry")
    scores = [x["score"] for x in res]
    assert scores == sorted(scores, reverse=True) and all(0 <= s <= 100 for s in scores)
    by = {x["destination"]["slug"]: x for x in res}
    assert "bali" not in by and any(e["reason"].startswith("it typically costs") for e in body["excluded"])   # ~4x the budget: removed, with the reason
    assert "beaches" in by["pondicherry"]["explanation"].lower() and "fits your ₹15,000 per-person budget" in by["pondicherry"]["explanation"]
    assert "fits your" not in by["goa"]["explanation"] and by["goa"]["warnings"]       # Goa (₹18,000) honestly does not claim to fit
    assert set(by["pondicherry"]["breakdown"]) >= {"category", "style", "budget", "popularity"}
    assert body["algorithm_version"] == "content-based-v2"
    hist = client.get("/api/recommendations/history", headers=a).json()
    assert len(hist) == 1 and hist[0]["result_count"] == len(res)
    assert client.get("/api/recommendations", headers=a).json()["run_id"] == body["run_id"]


def test_recommendations_use_saved_preferences_and_are_deterministic(client, make_user, seed_destinations):
    a, _ = make_user("Asha")
    b, _ = make_user("Bala")
    client.patch("/api/users/me/preferences", json={"preferred_categories": ["Historical"], "default_budget": 20000}, headers=a)
    r1 = client.post("/api/recommendations", json={}, headers=a).json()
    r2 = client.post("/api/recommendations", json={}, headers=a).json()
    assert [x["destination"]["slug"] for x in r1["results"][:2]] in (["jaipur", "hampi"], ["hampi", "jaipur"])
    assert [x["destination"]["slug"] for x in r1["results"]] == [x["destination"]["slug"] for x in r2["results"]]
    assert r1["input_preferences"]["source"] == "profile"
    assert client.get("/api/recommendations/history", headers=b).json() == []  # history is per user


def test_engine_unit_budget_fade():
    from decimal import Decimal
    from app.services.recommendation.engine import Facts, History, Prefs, score_destination
    f = lambda b: Facts("x", "Goa", "Beaches", "India", "goa", Decimal(b), 50, None)
    p = Prefs(categories=["Beaches"], budget_total=10000, strict_budget=False)
    cheap, mid, far = (score_destination(f(b), p, History()).score for b in (9000, 13000, 19000))
    assert cheap > mid > far


# ------------------------------------------------------------ maps
class FakeRouter:
    def route(self, points, mode):
        return RouteResult(source="fake-osrm", travel_mode=mode, distance_meters=12345.6, duration_seconds=900.2,
                           geojson={"type": "LineString", "coordinates": [[lng, lat] for lat, lng in points]}, legs=[{"distance_meters": 12345.6, "duration_seconds": 900.2}])


class DownRouter:
    def route(self, points, mode):
        raise UpstreamError("The routing service is unavailable right now.", code="routing_unavailable")


class FakeGeocoder:
    def search(self, q, limit):
        return [GeocodeHit(display_name="Baga Beach, Goa, India", latitude=15.5553, longitude=73.7517, category="natural")]


@pytest.fixture
def providers():
    app.dependency_overrides[maps.get_router] = lambda: FakeRouter()
    app.dependency_overrides[maps.get_geocoder] = lambda: FakeGeocoder()
    yield
    app.dependency_overrides.clear()


STOPS = [{"latitude": 15.5553, "longitude": 73.7517}, {"latitude": 15.4925, "longitude": 73.7737}]


def test_maps_endpoints_require_login(client):
    assert client.get("/api/maps/geocode?q=goa").status_code == 401
    assert client.get("/api/maps/route?points=1,1;2,2").status_code == 401


def test_geocode_and_route_validation(client, make_user, providers):
    a, _ = make_user("Asha")
    assert client.get("/api/maps/geocode?q=baga", headers=a).json()[0]["latitude"] == 15.5553
    ok = client.get("/api/maps/route?points=15.5553,73.7517;15.4925,73.7737", headers=a)
    assert ok.status_code == 200 and ok.json()["is_real_road_route"] is True and ok.json()["distance_meters"] == 12345.6
    for bad in ("15.5,73.7", "abc;def", "95,10;10,10", "1,1;2,2;" + ";".join(["3,3"] * 30)):
        assert client.get(f"/api/maps/route?points={bad}", headers=a).status_code == 422, bad


def test_trip_routes_saved_listed_deleted_with_permissions(client, make_user, providers):
    a, _ = make_user("Asha")
    v, _ = make_user("Veena")
    s, _ = make_user("Stranger")
    t = mk_trip(client, a)
    add_member(client, a, v, "veena@example.com", t["id"], "viewer")
    body = {"day_number": 1, "route_name": "Day 1", "travel_mode": "driving", "stops": STOPS}
    r = client.post(f"/api/trips/{t['id']}/routes", json=body, headers=a)
    assert r.status_code == 201 and r.json()["distance_meters"] == 12345.6 and r.json()["duration_seconds"] == 900
    assert r.json()["route_geojson"]["properties"]["source"] == "fake-osrm"
    assert client.post(f"/api/trips/{t['id']}/routes", json=body, headers=v).status_code == 403
    assert len(client.get(f"/api/trips/{t['id']}/routes", headers=v).json()) == 1
    assert client.get(f"/api/trips/{t['id']}/routes", headers=s).status_code == 404
    assert client.delete(f"/api/routes/{r.json()['id']}", headers=v).status_code == 403
    assert client.delete(f"/api/routes/{r.json()['id']}", headers=a).status_code == 204


def test_provider_failure_returns_error_and_saves_nothing(client, make_user):
    app.dependency_overrides[maps.get_router] = lambda: DownRouter()
    try:
        a, _ = make_user("Asha")
        t = mk_trip(client, a)
        r = client.post(f"/api/trips/{t['id']}/routes", json={"day_number": 1, "stops": STOPS}, headers=a)
        assert r.status_code == 502 and r.json()["error"]["code"] == "routing_unavailable"
        assert client.get(f"/api/trips/{t['id']}/routes", headers=a).json() == []
        assert client.get("/api/maps/route?points=1,1;2,2", headers=a).status_code == 502
    finally:
        app.dependency_overrides.clear()


def test_osrm_provider_parsing_and_errors():
    ok = {"code": "Ok", "routes": [{"distance": 5000.5, "duration": 400.2, "geometry": {"type": "LineString", "coordinates": [[73.75, 15.55], [73.77, 15.49]]},
                                    "legs": [{"distance": 5000.5, "duration": 400.2}]}]}
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["ua"] = str(req.url), req.headers["user-agent"]
        return httpx.Response(200, json=ok)

    p = maps.OsrmProvider("https://osrm.test", "OneHopTest/1.0", httpx.Client(transport=httpx.MockTransport(handler)))
    r = p.route([(15.5553, 73.7517), (15.4925, 73.7737)], "driving")
    assert r.is_real_road_route and r.source == "osrm" and r.distance_meters == 5000.5
    assert "/route/v1/driving/73.751700,15.555300;73.773700,15.492500" in seen["url"] and seen["ua"] == "OneHopTest/1.0"  # lng,lat order

    from app.core.exceptions import ValidationFailed
    with pytest.raises(ValidationFailed):
        p.route([(1, 1), (2, 2)], "walking")                                # public demo server is car-only: refuse, don't fake
    down = maps.OsrmProvider("https://osrm.test", "x", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))))
    with pytest.raises(UpstreamError):
        down.route([(1, 1), (2, 2)], "driving")
    noroute = maps.OsrmProvider("https://osrm.test", "x", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"code": "NoRoute"}))))
    with pytest.raises(UpstreamError) as e:
        noroute.route([(1, 1), (2, 2)], "driving")
    assert e.value.code == "no_route"


def test_nominatim_provider_parsing_cache_and_failure(monkeypatch):
    monkeypatch.setattr(maps.time, "sleep", lambda s: None)
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(200, json=[{"display_name": "Baga, Goa", "lat": "15.5553", "lon": "73.7517", "category": "natural"}])

    p = maps.NominatimProvider("https://nom.test", "OneHopTest/1.0", httpx.Client(transport=httpx.MockTransport(handler)))
    assert p.search("baga", 5)[0].latitude == 15.5553
    p.search("Baga", 5)
    assert len(calls) == 1 and calls[0].headers["user-agent"] == "OneHopTest/1.0"   # cached; identifies the app
    bad = maps.NominatimProvider("https://nom.test", "x", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429))))
    with pytest.raises(UpstreamError):
        bad.search("x", 1)
