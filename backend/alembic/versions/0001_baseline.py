"""Baseline: the 17 tables already exist (created from onehop_schema.sql).

This revision intentionally does nothing. Run `alembic stamp head` ONCE to tell Alembic
that the existing database is at this revision. Future changes go in new revisions.

Revision ID: 0001_baseline
"""
revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
