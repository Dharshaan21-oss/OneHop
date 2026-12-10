"""Detects optional database features so the app runs both before and after the approved migration 0002."""
from functools import lru_cache

from sqlalchemy import inspect

from app.database.connection import engine

_META = {"recommended_min_days", "recommended_max_days", "best_months", "tags"}


@lru_cache
def destination_metadata_available() -> bool:
    return _META <= {c["name"] for c in inspect(engine).get_columns("destinations")}
