"""In-process pub/sub for live updates.

Channels: `trip:<id>` (members of a trip) and `user:<id>` (one person's own events, e.g. new notifications).
Messages are deliberately tiny ({"type", "trip_id", "actor_id", "at"}); clients re-fetch data over the normal
REST API, so authorization is always enforced by the same code as everywhere else.

Limitation: one process only. With several workers you would put Redis pub/sub behind `publish`.
"""
import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone

from fastapi import WebSocket
from sqlalchemy.orm import Session

from app.core.events import after_commit

log = logging.getLogger("onehop.ws")


class Hub:
    def __init__(self) -> None:
        self.loop: asyncio.AbstractEventLoop | None = None
        self.channels: dict[str, set[WebSocket]] = {}
        self.owner: dict[WebSocket, uuid.UUID] = {}
        self.expires: dict[WebSocket, float] = {}

    # ---- called from async WebSocket handlers
    def register(self, ws: WebSocket, user_id: uuid.UUID, exp: float) -> None:
        self.loop = asyncio.get_running_loop()
        self.owner[ws], self.expires[ws] = user_id, exp
        self.join(f"user:{user_id}", ws)

    def join(self, channel: str, ws: WebSocket) -> None:
        self.channels.setdefault(channel, set()).add(ws)

    def leave_all(self, ws: WebSocket) -> None:
        for members in self.channels.values():
            members.discard(ws)
        self.owner.pop(ws, None)
        self.expires.pop(ws, None)

    def connections_for(self, user_id: uuid.UUID) -> int:
        return sum(1 for u in self.owner.values() if u == user_id)

    # ---- called from anywhere (including sync request threads)
    def publish(self, channel: str, message: dict) -> None:
        if self.loop is None or self.loop.is_closed():
            return
        asyncio.run_coroutine_threadsafe(self._send(channel, message), self.loop)

    def revoke(self, trip_id: uuid.UUID, user_id: uuid.UUID) -> None:
        """Stop sending a trip's events to a user who was removed from it."""
        if self.loop is None or self.loop.is_closed():
            return
        def _do() -> None:
            for ws in list(self.channels.get(f"trip:{trip_id}", ())):
                if self.owner.get(ws) == user_id:
                    self.channels[f"trip:{trip_id}"].discard(ws)
        self.loop.call_soon_threadsafe(_do)

    async def _send(self, channel: str, message: dict) -> None:
        now = time.time()
        for ws in list(self.channels.get(channel, ())):
            try:
                if self.expires.get(ws, 0) < now:  # access token ran out: client must reconnect with a fresh one
                    await ws.close(code=4401)
                    self.leave_all(ws)
                    continue
                await ws.send_json(message)
            except Exception:
                self.leave_all(ws)


hub = Hub()


def _envelope(type_: str, **data) -> dict:
    return {"type": type_, "at": datetime.now(timezone.utc).isoformat(), **{k: str(v) if isinstance(v, uuid.UUID) else v for k, v in data.items()}}


def emit_trip(db: Session, trip_id: uuid.UUID, type_: str, actor_id: uuid.UUID | None) -> None:
    """Queue a live update for everybody watching this trip; sent after the transaction commits."""
    after_commit(db, lambda: hub.publish(f"trip:{trip_id}", _envelope(type_, trip_id=trip_id, actor_id=actor_id)))


def emit_user(db: Session, user_id: uuid.UUID, type_: str, **data) -> None:
    after_commit(db, lambda: hub.publish(f"user:{user_id}", _envelope(type_, **data)))


def revoke_after_commit(db: Session, trip_id: uuid.UUID, user_id: uuid.UUID) -> None:
    after_commit(db, lambda: hub.revoke(trip_id, user_id))
