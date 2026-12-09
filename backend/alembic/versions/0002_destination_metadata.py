"""PROPOSED, additive and reversible: optional trip-planning metadata on destinations.

Adds four NULLABLE columns (no existing data is touched, nothing is dropped, no defaults rewrite rows):
  recommended_min_days / recommended_max_days  how many days a trip there usually needs
  best_months                                  months (1-12) that are good to visit
  tags                                         activities/themes, e.g. {'rafting','yoga'}
The recommender uses them for trip-duration and season matching. Without them it still works with its other signals.

BEFORE running:  pg_dump a backup, then `alembic upgrade head`, then `python -m scripts.seed_destinations` (backfills values).
Undo:            `alembic downgrade 0001_baseline` (drops ONLY these four columns).

Revision ID: 0002_destination_metadata
"""
from alembic import op

revision = "0002_destination_metadata"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE destinations ADD COLUMN IF NOT EXISTS recommended_min_days SMALLINT CHECK (recommended_min_days IS NULL OR recommended_min_days > 0)")
    op.execute("ALTER TABLE destinations ADD COLUMN IF NOT EXISTS recommended_max_days SMALLINT CHECK (recommended_max_days IS NULL OR recommended_max_days > 0)")
    op.execute("ALTER TABLE destinations ADD COLUMN IF NOT EXISTS best_months SMALLINT[]")
    op.execute("ALTER TABLE destinations ADD COLUMN IF NOT EXISTS tags TEXT[]")


def downgrade() -> None:
    for col in ("tags", "best_months", "recommended_max_days", "recommended_min_days"):
        op.execute(f"ALTER TABLE destinations DROP COLUMN IF EXISTS {col}")
