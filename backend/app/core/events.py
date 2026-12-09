"""Run side effects (live updates, emails) ONLY after the database transaction has really committed.

Why: if we pushed a WebSocket message or sent an email before COMMIT and the transaction then failed, users
would be told about something that never happened. Services call `after_commit(db, fn)`; this module runs the
functions once the session commits, and throws them away on rollback.
"""
import logging
from collections.abc import Callable

from sqlalchemy import event
from sqlalchemy.orm import Session

log = logging.getLogger("onehop.events")
_KEY = "after_commit_callbacks"


def after_commit(db: Session, fn: Callable[[], None]) -> None:
    db.info.setdefault(_KEY, []).append(fn)


@event.listens_for(Session, "after_commit")
def _run(session: Session) -> None:
    for fn in session.info.pop(_KEY, []):
        try:
            fn()
        except Exception:  # a failing side effect must never break the request that already succeeded
            log.exception("after-commit callback failed")


@event.listens_for(Session, "after_rollback")
def _discard(session: Session) -> None:
    session.info.pop(_KEY, None)
