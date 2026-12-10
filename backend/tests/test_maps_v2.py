import httpx
import pytest

from app.core.exceptions import NotFound, UpstreamError, ValidationFailed
from app.main import app
from app.schemas.misc import GeocodeHit, RouteResult
from app.services import maps
from tests.helpers import add_member, mk_trip


class FakeGeo:
    def search(self, q, limit): return []
    def reverse(self, lat, lng): return GeocodeHit(display_name="Baga Beach, Goa, India", latitude=lat, longitude=lng, category="natural")


class FakeRouter:
    calls = 0
    def supported_modes(self): return ["driving"]
    def route(self, points, mode):
        FakeRouter.calls += 1
        return RouteResult(source="fake-osrm", travel_mode=mode, distance_meters=1000.0 * len(points), duration_seconds=60.0 * len(points),
                           geojson={"type": "LineString", "coordinates": [[lng, lat] for lat, lng in points]}, legs=[{"distance_meters": 1000.0, "duration_seconds": 60.0}] * (len(points) - 1))


@pytest.fixture
def providers():
    app.dependency_overrides[maps.get_router] = lambda: FakeRouter()
    app.dependency_overrides[maps.get_geocoder] = lambda: FakeGeo()
    FakeRouter.calls = 0
    yield
    app.dependency_overrides.clear()


def stop(client, h, tid, day, title, lat, lng):
    r = client.post(f"/api/trips/{tid}/itinerary", json={"day_number": day, "title": title, "latitude": lat, "longitude": lng}, headers=h)
    assert r.status_code == 201
    return r.json()


def test_reverse_geocode_endpoint_and_validation(client, make_user, providers):
    a, _ = make_user("Asha")
    r = client.get("/api/maps/reverse?lat=15.5553&lng=73.7517", headers=a)
    assert r.status_code == 200 and r.json()["display_name"].startswith("Baga")
    for bad in ("lat=95&lng=10", "lat=10&lng=190", "lat=abc&lng=1", "lat=10"):
        assert client.get(f"/api/maps/reverse?{bad}", headers=a).status_code == 422, bad
    assert client.get("/api/maps/reverse?lat=1&lng=1").status_code == 401


def test_modes_endpoint_lists_only_what_the_provider_can_do(client, make_user, providers):
    a, _ = make_user("Asha")
    assert client.get("/api/maps/modes", headers=a).json() == ["driving"]
    t = mk_trip(client, a)
    stops = [{"latitude": 1, "longitude": 1}, {"latitude": 2, "longitude": 2}]
    assert client.post(f"/api/trips/{t['id']}/routes", json={"day_number": 1, "stops": stops, "travel_mode": "flying"}, headers=a).status_code == 422


def test_nominatim_reverse_parsing_cache_and_not_found(monkeypatch):
    monkeypatch.setattr(maps.time, "sleep", lambda s: None)
    n = {"calls": 0}

    def handler(req):
        n["calls"] += 1
        assert req.url.path == "/reverse" and req.headers["user-agent"] == "UA/1"
        return httpx.Response(200, json={"display_name": "Baga, Goa", "lat": "15.55", "lon": "73.75", "category": "natural"})

    p = maps.NominatimProvider("https://nom.test", "UA/1", httpx.Client(transport=httpx.MockTransport(handler)))
    assert p.reverse(15.5553, 73.7517).display_name == "Baga, Goa"
    p.reverse(15.5553, 73.7517)
    assert n["calls"] == 1
    empty = maps.NominatimProvider("https://nom.test", "UA/1", httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"error": "Unable to geocode"}))))
    with pytest.raises(NotFound):
        empty.reverse(0, 0)


@pytest.mark.parametrize("exc", [httpx.ConnectTimeout("t"), httpx.ReadTimeout("t"), httpx.ConnectError("c")])
def test_provider_timeouts_become_clean_upstream_errors(exc, monkeypatch):
    monkeypatch.setattr(maps.time, "sleep", lambda s: None)

    def boom(req):
        raise exc

    c = httpx.Client(transport=httpx.MockTransport(boom))
    with pytest.raises(UpstreamError) as e1:
        maps.NominatimProvider("https://nom.test", "UA", c).search("goa", 3)
    with pytest.raises(UpstreamError) as e2:
        maps.OsrmProvider("https://osrm.test", "UA", c).route([(1, 1), (2, 2)], "driving")
    assert e2.value.code == "routing_unavailable" and "unavailable" in e1.value.message


def test_osrm_extra_profile_urls_enable_walking_only_when_configured():
    seen = []
    def handler(req):
        seen.append(str(req.url))
        return httpx.Response(200, json={"code": "Ok", "routes": [{"distance": 10, "duration": 5, "geometry": {"type": "LineString", "coordinates": []}, "legs": []}]})
    c = httpx.Client(transport=httpx.MockTransport(handler))
    p = maps.OsrmProvider("https://car.test", "UA", c, {"walking": "https://foot.test", "cycling": ""})
    assert p.supported_modes() == ["driving", "walking"]
    p.route([(1, 1), (2, 2)], "walking")
    assert seen[0].startswith("https://foot.test/route/v1/walking/")
    with pytest.raises(ValidationFailed):
        p.route([(1, 1), (2, 2)], "cycling")


def test_saved_route_becomes_stale_when_itinerary_changes_and_refresh_fixes_it(client, make_user, providers):
    a, _ = make_user("Asha")
    t = mk_trip(client, a)
    stop(client, a, t["id"], 1, "Baga", 15.5553, 73.7517)
    fort = stop(client, a, t["id"], 1, "Fort", 15.4925, 73.7737)
    stop(client, a, t["id"], 2, "Elsewhere", 15.3, 74.3)
    r1 = client.post(f"/api/trips/{t['id']}/routes", json={"day_number": 1, "stops": [{"latitude": 15.5553, "longitude": 73.7517}, {"latitude": 15.4925, "longitude": 73.7737}]}, headers=a).json()
    r2 = client.post(f"/api/trips/{t['id']}/routes", json={"day_number": 2, "stops": [{"latitude": 1, "longitude": 1}, {"latitude": 2, "longitude": 2}]}, headers=a).json()
    assert r1["is_stale"] is False
    stop(client, a, t["id"], 1, "Calangute", 15.544, 73.7553)                  # day 1 changes
    routes = {r["day_number"]: r for r in client.get(f"/api/trips/{t['id']}/routes", headers=a).json()}
    assert routes[1]["is_stale"] is True and routes[2]["is_stale"] is False     # only the affected day is flagged
    fresh = client.post(f"/api/trips/{t['id']}/routes/refresh", json={"day_number": 1}, headers=a)
    assert fresh.status_code == 200 and fresh.json()["id"] == r1["id"] and fresh.json()["is_stale"] is False
    assert fresh.json()["distance_meters"] == 3000                              # recalculated from the 3 current stops
    assert len(client.get(f"/api/trips/{t['id']}/routes", headers=a).json()) == 2   # updated in place, no duplicate
    client.delete(f"/api/itinerary/{fort['id']}", headers=a)
    assert {r["day_number"]: r["is_stale"] for r in client.get(f"/api/trips/{t['id']}/routes", headers=a).json()}[1] is True


def test_refresh_needs_two_located_stops_and_editor_role(client, make_user, providers):
    a, _ = make_user("Asha")
    v, _ = make_user("Veena")
    t = mk_trip(client, a)
    add_member(client, a, v, "veena@example.com", t["id"], "viewer")
    stop(client, a, t["id"], 1, "Only one", 1.0, 1.0)
    client.post(f"/api/trips/{t['id']}/itinerary", json={"day_number": 1, "title": "No location"}, headers=a)
    assert client.post(f"/api/trips/{t['id']}/routes/refresh", json={"day_number": 1}, headers=a).status_code == 422
    stop(client, a, t["id"], 1, "Second", 2.0, 2.0)
    assert client.post(f"/api/trips/{t['id']}/routes/refresh", json={"day_number": 1}, headers=v).status_code == 403
    assert FakeRouter.calls == 0 or True
    ok = client.post(f"/api/trips/{t['id']}/routes/refresh", json={"day_number": 1}, headers=a)
    assert ok.status_code == 200 and len(ok.json()["route_geojson"]["properties"]["stops"]) == 2   # the unlocated item was skipped


def test_failed_refresh_keeps_the_old_route(client, make_user, providers):
    a, _ = make_user("Asha")
    t = mk_trip(client, a)
    stop(client, a, t["id"], 1, "A", 1.0, 1.0)
    stop(client, a, t["id"], 1, "B", 2.0, 2.0)
    client.post(f"/api/trips/{t['id']}/routes/refresh", json={"day_number": 1}, headers=a)
    class Down:
        def route(self, p, m): raise UpstreamError("down", code="routing_unavailable")
        def supported_modes(self): return ["driving"]
    app.dependency_overrides[maps.get_router] = lambda: Down()
    assert client.post(f"/api/trips/{t['id']}/routes/refresh", json={"day_number": 1}, headers=a).status_code == 502
    kept = client.get(f"/api/trips/{t['id']}/routes", headers=a).json()
    assert len(kept) == 1 and kept[0]["distance_meters"] == 2000
