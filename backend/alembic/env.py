from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.core.config import get_settings
from app.database import models  # noqa: F401  (registers all tables on Base.metadata)
from app.database.base import Base

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):
    # Never let autogenerate propose DROPPING something that exists in the DB but not in our models.
    # (tables, indexes and unique constraints that exist in PostgreSQL via onehop_schema.sql are the source of truth)
    if type_ in ("table", "index", "unique_constraint") and reflected and compare_to is None:
        return False
    return True


def run_migrations_online() -> None:
    engine = create_engine(get_settings().database_url)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata, include_object=include_object, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


run_migrations_online()
