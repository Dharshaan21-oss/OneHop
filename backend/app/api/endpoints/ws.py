"""WebSocket endpoint:  ws://localhost:8000/api/ws

Protocol (JSON messages):
  client -> {"type":"auth","token":"<access token>"}          must be the FIRST message (within a few seconds)
  server -> {"type":"auth.ok"}                                 (then you automatically get your own `notification.created` events)
  client -> {"type":"subscribe","trip_id":"<uuid>"}            allowed only for ACCEPTED members of that trip
  server -> {"type":"subscribed","trip_id":...}  or  {"type":"error","code":"forbidden"}
  server -> {"type":"itinerary.changed"|"expense.changed"|"booking.changed"|"member.changed"|"trip.updated"|"route.changed", "trip_id", "actor_id", "at"}
The token is sent in a message, not in the URL, so it never ends up in server or proxy logs.
"""
import asyncio
import logging
import uuid

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select

from app.core.config import get_settings
from app.core.exceptions import Unauthorized
from app.core.security import decode_access_payload
from app.database.connection import SessionLocal
from app.database.models import TripMember, User
from app.websockets.hub import hub

router = APIRouter(tags=["live"])
log = logging.getLogger("onehop.ws")


def _active_user(user_id: uuid.UUID) -> bool:
    with SessionLocal() as db:
        u = db.get(User, user_id)
        return bool(u and u.account_status == "active")


def _is_member(user_id: uuid.UUID, trip_id: uuid.UUID) -> bool:
    with SessionLocal() as db:
        return db.scalar(select(TripMember.id).where(TripMember.trip_id == trip_id, TripMember.user_id == user_id,
                                                      TripMember.invitation_status == "accepted")) is not None


@router.websocket("/ws")
async def live(ws: WebSocket) -> None:
    s = get_settings()
    origin = ws.headers.get("origin")
    if origin and origin != s.frontend_origin:  # blocks pages on other websites from opening this socket with your cookies
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        first = await asyncio.wait_for(ws.receive_json(), timeout=s.ws_auth_timeout_seconds)
        if not isinstance(first, dict) or first.get("type") != "auth":
            raise Unauthorized("auth required")
        payload = decode_access_payload(str(first.get("token", "")))
        user_id = uuid.UUID(payload["sub"])
        if not await run_in_threadpool(_active_user, user_id):
            raise Unauthorized("inactive")
    except (Unauthorized, asyncio.TimeoutError, WebSocketDisconnect, ValueError, TypeError):
        try:
            await ws.close(code=4401)
        except RuntimeError:
            pass
        return
    if hub.connections_for(user_id) >= s.ws_max_connections_per_user:
        await ws.close(code=4429)
        return
    hub.register(ws, user_id, float(payload["exp"]))
    await ws.send_json({"type": "auth.ok"})
    try:
        while True:
            msg = await ws.receive_json()
            kind = msg.get("type") if isinstance(msg, dict) else None
            if kind == "subscribe":
                try:
                    trip_id = uuid.UUID(str(msg.get("trip_id")))
                except ValueError:
                    await ws.send_json({"type": "error", "code": "bad_trip_id"})
                    continue
                if await run_in_threadpool(_is_member, user_id, trip_id):
                    hub.join(f"trip:{trip_id}", ws)
                    await ws.send_json({"type": "subscribed", "trip_id": str(trip_id)})
                else:
                    await ws.send_json({"type": "error", "code": "forbidden", "trip_id": str(trip_id)})
            elif kind == "unsubscribe":
                hub.channels.get(f"trip:{msg.get('trip_id')}", set()).discard(ws)
            elif kind == "ping":
                await ws.send_json({"type": "pong"})
            else:
                await ws.send_json({"type": "error", "code": "unknown_message"})
    except WebSocketDisconnect:
        pass
    except Exception:
        log.exception("websocket error")
    finally:
        hub.leave_all(ws)
