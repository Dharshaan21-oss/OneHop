"""Small in-memory limiter. Fine for one process; use Redis if you ever run several workers."""
import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.config import get_settings
from app.core.exceptions import TooManyRequests

_hits: dict[str, deque[float]] = defaultdict(deque)
_fails: dict[str, list[float]] = defaultdict(list)
LOCK_AFTER, LOCK_SECONDS = 5, 15 * 60


def limit(name: str, max_calls: int, per_seconds: int):
    def dep(request: Request) -> None:
        if not get_settings().rate_limit_enabled:
            return
        key = f"{name}:{request.client.host if request.client else 'unknown'}"
        q, now = _hits[key], time.monotonic()
        while q and now - q[0] > per_seconds:
            q.popleft()
        if len(q) >= max_calls:
            raise TooManyRequests("Too many requests. Please wait and try again.")
        q.append(now)
    return dep


def check_locked(email: str) -> None:
    if not get_settings().rate_limit_enabled:
        return
    now = time.monotonic()
    _fails[email] = [t for t in _fails[email] if now - t < LOCK_SECONDS]
    if len(_fails[email]) >= LOCK_AFTER:
        raise TooManyRequests("Too many failed attempts. Try again in a few minutes.")


def record_failure(email: str) -> None:
    _fails[email].append(time.monotonic())


def clear_failures(email: str) -> None:
    _fails.pop(email, None)


def reset_all() -> None:
    _hits.clear()
    _fails.clear()
