from fastapi import APIRouter, Response
from sqlalchemy import text

from app.api.endpoints import auth, destinations, finance, maps, notifications, oauth, recommendations, trips, users, ws
from app.database.connection import engine

api = APIRouter(prefix="/api")


@api.get("/health", tags=["health"])
def health(response: Response):
    """Reports API + database status. Returns 503 if PostgreSQL is unreachable."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}
    except Exception:
        response.status_code = 503
        return {"status": "degraded", "database": "unreachable"}


for module in (auth, oauth, users, destinations, trips, finance, maps, recommendations, notifications, ws):
    api.include_router(module.router)
