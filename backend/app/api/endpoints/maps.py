import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import NotFound, ValidationFailed
from app.database.connection import get_db
from app.database.models import TripRoute, User
from app.websockets.hub import emit_trip
from app.middleware.ratelimit import limit
from app.schemas.misc import GeocodeHit, RouteRefreshIn, RouteResult, TravelMode, TripRouteCreate, TripRouteOut
from app.services import route_service
from app.services.access import get_trip_access
from app.services.maps import GeocodingProvider, RoutingProvider, get_geocoder, get_router

router = APIRouter(tags=["maps"])


def _parse_points(raw: str) -> list[tuple[float, float]]:
    try:
        pts = [tuple(float(x) for x in p.split(",")) for p in raw.split(";") if p.strip()]
        assert all(len(p) == 2 and -90 <= p[0] <= 90 and -180 <= p[1] <= 180 for p in pts)
    except (ValueError, AssertionError):
        raise ValidationFailed("points must look like 'lat,lng;lat,lng' with valid coordinates.") from None
    if not 2 <= len(pts) <= 25:
        raise ValidationFailed("Provide between 2 and 25 points.")
    return pts  # type: ignore[return-value]


@router.get("/maps/geocode", response_model=list[GeocodeHit], dependencies=[Depends(limit("geocode", 30, 60))])
def geocode(q: str = Query(..., min_length=2, max_length=200), limit_: int = Query(5, alias="limit", ge=1, le=10),
            _: User = Depends(get_current_user), geocoder: GeocodingProvider = Depends(get_geocoder)):
    return geocoder.search(q, limit_)


@router.get("/maps/route", response_model=RouteResult, dependencies=[Depends(limit("route", 30, 60))])
def route(points: str = Query(..., description="lat,lng;lat,lng;..."), mode: TravelMode = "driving",
          _: User = Depends(get_current_user), router_: RoutingProvider = Depends(get_router)):
    return router_.route(_parse_points(points), mode)


@router.get("/maps/reverse", response_model=GeocodeHit, dependencies=[Depends(limit("geocode", 30, 60))])
def reverse(lat: float = Query(..., ge=-90, le=90), lng: float = Query(..., ge=-180, le=180),
            _: User = Depends(get_current_user), geocoder: GeocodingProvider = Depends(get_geocoder)):
    return geocoder.reverse(lat, lng)


@router.get("/maps/modes", response_model=list[str])
def modes(_: User = Depends(get_current_user), router_: RoutingProvider = Depends(get_router)):
    """Travel modes the configured routing service can really calculate."""
    return router_.supported_modes()


@router.post("/trips/{trip_id}/routes", response_model=TripRouteOut, status_code=201, dependencies=[Depends(limit("route", 30, 60))])
def save_route(trip_id: uuid.UUID, data: TripRouteCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
               router_: RoutingProvider = Depends(get_router)):
    return route_service.save_route(db, user, trip_id, data, router_)


@router.post("/trips/{trip_id}/routes/refresh", response_model=TripRouteOut, dependencies=[Depends(limit("route", 30, 60))])
def refresh_route(trip_id: uuid.UUID, data: RouteRefreshIn, user: User = Depends(get_current_user), db: Session = Depends(get_db),
                  router_: RoutingProvider = Depends(get_router)):
    """Recalculate a day's saved route from the itinerary as it is NOW (after stops changed)."""
    return route_service.refresh_day(db, user, trip_id, data.day_number, data.travel_mode, router_)


@router.get("/trips/{trip_id}/routes", response_model=list[TripRouteOut])
def list_routes(trip_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_trip_access(db, trip_id, user)
    return list(db.scalars(select(TripRoute).where(TripRoute.trip_id == trip_id).order_by(TripRoute.day_number, TripRoute.created_at)))


@router.delete("/routes/{route_id}", status_code=204)
def delete_route(route_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(TripRoute, route_id)
    if r is None:
        raise NotFound("Route not found.")
    get_trip_access(db, r.trip_id, user, "editor")
    emit_trip(db, r.trip_id, "route.changed", user.id)
    db.delete(r)
    db.commit()
