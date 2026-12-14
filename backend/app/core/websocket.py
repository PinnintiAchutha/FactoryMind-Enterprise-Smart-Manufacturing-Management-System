"""WebSocket connection manager for real-time manufacturing updates."""

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, Set

from fastapi import WebSocket


class ConnectionManager:
    """Manages active WebSocket subscribers for live dashboard broadcasts."""

    def __init__(self) -> None:
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections.discard(websocket)

    async def broadcast(self, event_type: str, payload: Dict[str, Any]) -> None:
        """Broadcast a structured event to all connected dashboard clients."""
        if not self.active_connections:
            return
        message = {
            "event": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": payload,
        }
        stale: Set[WebSocket] = set()
        for connection in list(self.active_connections):
            try:
                await connection.send_json(message)
            except Exception:
                stale.add(connection)
        for conn in stale:
            self.disconnect(conn)

    def broadcast_sync(self, event_type: str, payload: Dict[str, Any]) -> None:
        """Schedule broadcast safely from synchronous route handlers if an event loop exists."""
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(event_type, payload))
        except RuntimeError:
            # No running event loop (e.g., unit tests or CLI scripts)
            pass


ws_manager = ConnectionManager()
