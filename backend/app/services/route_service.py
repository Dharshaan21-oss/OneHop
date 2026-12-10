"""Saved routes: always REAL road routes from the routing provider, never straight lines."""
import uuid

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationFailed
from app.database.models import ItineraryItem, TripRoute, User
from app.schemas.misc import TripRouteCreate
from app.services.access import get_trip_access
from app.services.maps import RoutingProvider
from app.websockets.hub import emit_trip


def _store(db: Session, trip_id: uuid.UUID, day: int, name: str | None, mode: str, stops: list[tuple[float, float]], router: RoutingProvider,
           existing: TripRoute | None = None) -> TripRoute:
    result = router.route(stops, mode)  # raises UpstreamError on failure, so nothing below runs and nothing is saved
    geo = {"type": "Feature", "geometry": result.geojson,
           "properties": {"source": result.source, "is_real_road_route": True, "stale": False,
                          "stops": [{"latitude": la, "longitude": lo} for la, lo in stops], "legs": result.legs}}
    row = existing or TripRoute(trip_id=trip_id, day_number=day, travel_mode=mode)
    row.route_name = name or row.route_name
    row.distance_meters, row.duration_seconds, row.route_geojson = round(result.distance_meters, 2), round(result.duration_seconds), geo
    db.add(row)
    return row


def save_route(db: Session, user: User, trip_id: uuid.UUID, data: TripRouteCreate, router: RoutingProvider) -> TripRoute:
    get_trip_access(db, trip_id, user, "editor")
    row = _store(db, trip_id, data.day_number, data.route_name, data.travel_mode, [(s.latitude, s.longitude) for s in data.stops], router)
    emit_trip(db, trip_id, "route.changed", user.id)
    db.commit()
    db.refresh(row)
    return row


def refresh_day(db: Session, user: User, trip_id: uuid.UUID, day: int, mode: str, router: RoutingProvider) -> TripRoute:
    """Recalculate a day's route from the CURRENT itinerary order (use after stops were added, moved or removed)."""
    get_trip_access(db, trip_id, user, "editor")
    items = db.scalars(select(ItineraryItem).where(ItineraryItem.trip_id == trip_id, ItineraryItem.day_number == day,
                                                   ItineraryItem.latitude.is_not(None), ItineraryItem.longitude.is_not(None))
                       .order_by(ItineraryItem.display_order, ItineraryItem.start_time)).all()
    if len(items) < 2:
        raise ValidationFailed("This day needs at least two itinerary stops with a location to build a route.")
    existing = db.scalar(select(TripRoute).where(TripRoute.trip_id == trip_id, TripRoute.day_number == day, TripRoute.travel_mode == mode)
                         .order_by(TripRoute.created_at.desc()).limit(1))
    row = _store(db, trip_id, day, None, mode, [(float(i.latitude), float(i.longitude)) for i in items], router, existing)
    emit_trip(db, trip_id, "route.changed", user.id)
    db.commit()
    db.refresh(row)
    return row


def mark_stale(db: Session, trip_id: uuid.UUID, days: list[int]) -> None:
    """The itinerary changed on these days: flag saved routes as out of date (the UI offers 'recalculate')."""
    if days:
        db.execute(text("UPDATE trip_routes SET route_geojson = jsonb_set(route_geojson, '{properties,stale}', 'true'::jsonb, true) "
                        "WHERE trip_id = :t AND day_number = ANY(:d) AND route_geojson IS NOT NULL"), {"t": trip_id, "d": days})
