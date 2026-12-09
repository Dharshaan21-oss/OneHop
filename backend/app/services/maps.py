"""Geocoding + routing behind small interfaces so providers can be swapped (Mapbox, Google, self-hosted OSRM...).

Real results only: if the provider fails we raise UpstreamError. We never draw a straight line
and call it a road route.
"""
import logging
import threading
import time
from typing import Protocol

import httpx

from app.core.config import get_settings
from app.core.exceptions import NotFound, UpstreamError, ValidationFailed
from app.schemas.misc import GeocodeHit, RouteResult

log = logging.getLogger("onehop.maps")


class GeocodingProvider(Protocol):
    def search(self, query: str, limit: int) -> list[GeocodeHit]: ...
    def reverse(self, lat: float, lng: float) -> GeocodeHit: ...


class RoutingProvider(Protocol):
    def route(self, points: list[tuple[float, float]], mode: str) -> RouteResult: ...  # points are (lat, lng)
    def supported_modes(self) -> list[str]: ...


class NominatimProvider:
    """Nominatim usage policy: identify your app (User-Agent), max 1 request/second, cache results."""
    def __init__(self, base_url: str, user_agent: str, client: httpx.Client | None = None):
        self.base, self.ua = base_url.rstrip("/"), user_agent
        self.client = client or httpx.Client(timeout=get_settings().http_timeout_seconds)
        self._lock, self._last = threading.Lock(), 0.0
        self._cache: dict[tuple[str, int], tuple[float, list[GeocodeHit]]] = {}
        self._rcache: dict[tuple[float, float], tuple[float, GeocodeHit]] = {}

    def _get(self, path: str, params: dict):
        with self._lock:  # serialise + throttle to 1 req/s (Nominatim usage policy)
            wait = 1.0 - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                r = self.client.get(f"{self.base}{path}", params=params, headers={"User-Agent": self.ua})
                r.raise_for_status()
                return r.json()
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("Nominatim failed: %s", type(exc).__name__)
                raise UpstreamError("The location search service is unavailable right now. Please try again shortly.", code="geocoder_unavailable") from exc

    def reverse(self, lat: float, lng: float) -> GeocodeHit:
        key = (round(lat, 5), round(lng, 5))
        hit = self._rcache.get(key)
        if hit and time.monotonic() - hit[0] < 3600:
            return hit[1]
        d = self._get("/reverse", {"lat": f"{lat:.6f}", "lon": f"{lng:.6f}", "format": "jsonv2"})
        if not isinstance(d, dict) or "error" in d or "display_name" not in d:
            raise NotFound("No place was found at these coordinates.")
        res = GeocodeHit(display_name=d["display_name"], latitude=float(d.get("lat", lat)), longitude=float(d.get("lon", lng)), category=d.get("category"))
        if len(self._rcache) > 500:
            self._rcache.clear()
        self._rcache[key] = (time.monotonic(), res)
        return res

    def search(self, query: str, limit: int) -> list[GeocodeHit]:
        key = (query.strip().lower(), limit)
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < 3600:
            return hit[1]
        data = self._get("/search", {"q": query, "format": "jsonv2", "limit": limit})
        hits = [GeocodeHit(display_name=d["display_name"], latitude=float(d["lat"]), longitude=float(d["lon"]), category=d.get("category"))
                for d in data]
        if len(self._cache) > 500:
            self._cache.clear()
        self._cache[key] = (time.monotonic(), hits)
        return hits


class OsrmProvider:
    # The public OSRM demo server only serves the car profile, so only "driving" is honest here.
    # A self-hosted OSRM with foot/bike profiles can extend this set.
    def __init__(self, base_url: str, user_agent: str, client: httpx.Client | None = None, extra_urls: dict[str, str] | None = None):
        self.bases = {"driving": base_url.rstrip("/"), **{m: u.rstrip("/") for m, u in (extra_urls or {}).items() if u}}
        self.ua = user_agent
        self.client = client or httpx.Client(timeout=15)

    @property
    def SUPPORTED_MODES(self) -> dict[str, str]:
        return {m: m for m in self.bases}

    def supported_modes(self) -> list[str]:
        return list(self.bases)

    def route(self, points: list[tuple[float, float]], mode: str) -> RouteResult:
        profile, base = self.SUPPORTED_MODES.get(mode), self.bases.get(mode)
        if profile is None or base is None:
            raise ValidationFailed(f"Travel mode '{mode}' is not supported by the configured routing service (supported: {', '.join(self.bases)}).")
        coords = ";".join(f"{lng:.6f},{lat:.6f}" for lat, lng in points)  # OSRM wants lng,lat
        try:
            r = self.client.get(f"{base}/route/v1/{profile}/{coords}", params={"overview": "full", "geometries": "geojson", "steps": "false"},
                                headers={"User-Agent": self.ua})
            if r.status_code == 400 or (r.status_code == 200 and r.json().get("code") == "NoRoute"):
                raise UpstreamError("No drivable road route was found between these places.", code="no_route")
            r.raise_for_status()
            data = r.json()
        except UpstreamError:
            raise
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("OSRM failed: %s", exc)
            raise UpstreamError("The routing service is unavailable right now. Please try again shortly.", code="routing_unavailable") from exc
        if data.get("code") != "Ok" or not data.get("routes"):
            raise UpstreamError("No drivable road route was found between these places.", code="no_route")
        route = data["routes"][0]
        return RouteResult(source="osrm", is_real_road_route=True, travel_mode=mode, distance_meters=route["distance"],
                           duration_seconds=route["duration"], geojson=route["geometry"],
                           legs=[{"distance_meters": l["distance"], "duration_seconds": l["duration"]} for l in route.get("legs", [])])


_geocoder: GeocodingProvider | None = None
_router: RoutingProvider | None = None


def get_geocoder() -> GeocodingProvider:
    global _geocoder
    if _geocoder is None:
        s = get_settings()
        _geocoder = NominatimProvider(s.nominatim_url, s.map_user_agent)
    return _geocoder


def get_router() -> RoutingProvider:
    global _router
    if _router is None:
        s = get_settings()
        _router = OsrmProvider(s.osrm_url, s.map_user_agent, httpx.Client(timeout=s.http_timeout_seconds + 5),
                               {"walking": s.osrm_url_walking, "cycling": s.osrm_url_cycling})
    return _router
