"""WebSocket endpoint for real-time factory floor & dashboard streaming."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.websocket import ws_manager

router = APIRouter(tags=["Real-Time Telemetry"])


@router.websocket("/ws/dashboard")
async def dashboard_websocket(websocket: WebSocket):
    """Stream real-time production, machine, sensor, and alert events."""
    await ws_manager.connect(websocket)
    try:
        await websocket.send_json({"event": "connected", "data": {"message": "FactoryMind real-time stream active"}})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event": "pong", "data": {}})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
