"""WebSocket ticket auth and live event broadcasting (RT-01, RT-02, RT-03)."""

import asyncio
import json
import secrets
import threading
import time
from collections import defaultdict
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

import problem
from auth import CurrentUser
from config import settings
from schemas import CamelModel

TICKET_TTL_SECONDS = 30.0
MAX_CONNECTIONS_PER_USER = 5
MAX_MESSAGE_BYTES = 1024

router = APIRouter(tags=["realtime"])


class WsTicketOut(CamelModel):
    ticket: str


class TicketStore:
    """In-memory single-use WebSocket ticket store (30-second TTL)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tickets: dict[str, tuple[int, float]] = {}

    def _prune(self, now: float) -> None:
        expired = [k for k, (_, exp) in self._tickets.items() if exp <= now]
        for key in expired:
            del self._tickets[key]

    def issue(self, user_id: int) -> str:
        now = time.monotonic()
        ticket = secrets.token_urlsafe(32)
        with self._lock:
            self._prune(now)
            self._tickets[ticket] = (user_id, now + TICKET_TTL_SECONDS)
        return ticket

    def consume(self, ticket: str | None) -> int | None:
        if not ticket:
            return None
        now = time.monotonic()
        with self._lock:
            self._prune(now)
            entry = self._tickets.pop(ticket, None)
        if entry is None:
            return None
        user_id, expires_at = entry
        if expires_at <= now:
            return None
        return user_id


class ConnectionHub:
    """Tracks active WebSocket connections and broadcasts JSON events safely."""

    def __init__(self) -> None:
        self._connections: dict[int, set[WebSocket]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        self._loop = loop

    def count_for_user(self, user_id: int) -> int:
        return len(self._connections.get(user_id, ()))

    def add(self, user_id: int, ws: WebSocket) -> None:
        self._connections[user_id].add(ws)

    def remove(self, user_id: int, ws: WebSocket) -> None:
        sockets = self._connections.get(user_id)
        if not sockets:
            return
        sockets.discard(ws)
        if not sockets:
            del self._connections[user_id]

    async def broadcast(self, event: dict[str, Any]) -> None:
        payload = json.dumps(event)
        targets = [
            (uid, ws)
            for uid, sockets in list(self._connections.items())
            for ws in list(sockets)
        ]
        for uid, ws in targets:
            try:
                await ws.send_text(payload)
            except Exception:
                self.remove(uid, ws)

    def broadcast_threadsafe(self, event: dict[str, Any]) -> None:
        """Schedule a broadcast from a sync FastAPI route without blocking."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            loop.create_task(self.broadcast(event))
        else:
            asyncio.run_coroutine_threadsafe(self.broadcast(event), loop)


tickets = TicketStore()
hub = ConnectionHub()


def origin_allowed(origin: str | None) -> bool:
    if not origin:
        return False
    normalized = origin.strip().rstrip("/")
    return normalized in settings.allowed_origins


@router.post(
    "/ws/ticket",
    response_model=WsTicketOut,
    summary="Issue a single-use 30-second WebSocket ticket",
    responses=problem.errors(401),
)
def issue_ws_ticket(user: CurrentUser):
    return WsTicketOut(ticket=tickets.issue(user.id))


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    # Cross-Site WebSocket Hijacking protection (RT-02).
    if not origin_allowed(websocket.headers.get("origin")):
        await websocket.close(code=4401)
        return

    user_id = tickets.consume(websocket.query_params.get("ticket"))
    if user_id is None:
        await websocket.close(code=4401)
        return

    if hub.count_for_user(user_id) >= MAX_CONNECTIONS_PER_USER:
        await websocket.accept()
        await websocket.close(code=4429, reason="Too many connections")
        return

    await websocket.accept()
    hub.add(user_id, websocket)
    try:
        while True:
            frame = await websocket.receive()
            if frame["type"] == "websocket.disconnect":
                return
            raw = frame.get("text")
            if raw is None:
                await websocket.close(code=1008)
                return
            if len(raw.encode("utf-8")) > MAX_MESSAGE_BYTES:
                await websocket.close(code=1008, reason="Message too large")
                return
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.close(code=1008, reason="Invalid message")
                return
            if message != {"type": "ping"}:
                await websocket.close(code=1008, reason="Unsupported message")
                return
            await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        pass
    finally:
        hub.remove(user_id, websocket)
