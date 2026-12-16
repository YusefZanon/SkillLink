"""In-process WebSocket connection registry (single uvicorn worker).

connect/disconnect are synchronous (no awaits), so they are atomic on the event loop
and cannot be interrupted by task cancellation.
"""
import asyncio
import logging
import uuid
from collections import defaultdict
from collections.abc import Coroutine

from fastapi import WebSocket

log = logging.getLogger(__name__)

_background: set[asyncio.Task] = set()


def run_in_background(coro: Coroutine) -> None:
    """Runs a coroutine independently of the current task (survives its cancellation)."""
    task = asyncio.create_task(coro)
    _background.add(task)
    task.add_done_callback(_background.discard)


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[uuid.UUID, set[WebSocket]] = defaultdict(set)

    def connect(self, user_id: uuid.UUID, websocket: WebSocket) -> bool:
        """Registers a socket. Returns True if this is the user's first connection (came online)."""
        first = not self._connections[user_id]
        self._connections[user_id].add(websocket)
        return first

    def disconnect(self, user_id: uuid.UUID, websocket: WebSocket) -> bool:
        """Removes a socket. Returns True if the user has no connections left (went offline)."""
        sockets = self._connections.get(user_id)
        if not sockets or websocket not in sockets:
            return False
        sockets.discard(websocket)
        if not sockets:
            del self._connections[user_id]
            return True
        return False

    def is_online(self, user_id: uuid.UUID) -> bool:
        return bool(self._connections.get(user_id))

    async def send_to_user(self, user_id: uuid.UUID, event: dict) -> None:
        for websocket in list(self._connections.get(user_id, ())):
            try:
                await websocket.send_json(event)
            except Exception:  # noqa: BLE001 - a dead socket must not break the sender
                log.debug("Dropping dead websocket for %s", user_id)
                self.disconnect(user_id, websocket)

    async def close_user(self, user_id: uuid.UUID, code: int = 4401) -> None:
        for websocket in list(self._connections.get(user_id, ())):
            self.disconnect(user_id, websocket)
            try:
                await websocket.close(code=code)
            except Exception:  # noqa: BLE001
                pass


manager = ConnectionManager()
