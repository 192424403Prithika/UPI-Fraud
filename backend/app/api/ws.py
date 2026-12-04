"""JWT-authenticated WebSocket endpoint /ws/live for instant dashboard streaming."""

from __future__ import annotations

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.api.deps import decode_jwt_token
from app.services.broadcaster import Broadcaster

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/live")
async def websocket_live(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    """Stream real-time scored transactions, alerts, and metrics ticks."""
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        payload = decode_jwt_token(token)
        if payload.get("type") != "access":
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
    except Exception:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    broadcaster: Broadcaster = websocket.app.state.broadcaster
    await broadcaster.connect(websocket)
    try:
        while True:
            # Keep socket alive and listen for optional ping/noop frames
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        await broadcaster.disconnect(websocket)
    except Exception:
        await broadcaster.disconnect(websocket)
