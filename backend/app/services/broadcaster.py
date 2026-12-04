"""WebSocket connection manager with throttled metrics ticks and optional Redis pub/sub."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from fastapi import WebSocket


class Broadcaster:
    """Manages active /ws/live connections and broadcasts real-time JSON events."""

    def __init__(self, metrics_interval_sec: float = 1.0, redis_url: str = "") -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()
        self._metrics_interval_sec = metrics_interval_sec
        self._last_metrics_tick = 0.0
        self._redis_url = redis_url
        self._redis_client: Any = None
        self._redis_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        """Optionally connect to Redis pub/sub when REDIS_URL is configured."""
        if not self._redis_url:
            return
        try:
            import redis.asyncio as aioredis

            self._redis_client = aioredis.from_url(self._redis_url, decode_responses=True)
            pubsub = self._redis_client.pubsub()
            await pubsub.subscribe("upi_fraudwatch_events")
            self._redis_task = asyncio.create_task(self._redis_listener(pubsub))
        except Exception:
            self._redis_client = None

    async def stop(self) -> None:
        if self._redis_task:
            self._redis_task.cancel()
            try:
                await self._redis_task
            except asyncio.CancelledError:
                pass
        if self._redis_client:
            await self._redis_client.close()

    async def _redis_listener(self, pubsub: Any) -> None:
        async for msg in pubsub.listen():
            if msg.get("type") == "message":
                await self._send_raw_to_local(str(msg["data"]))

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    @property
    def active_count(self) -> int:
        return len(self._connections)

    async def _send_raw_to_local(self, payload_str: str) -> None:
        async with self._lock:
            clients = list(self._connections)
        if not clients:
            return

        stale: list[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_text(payload_str)
            except Exception:
                stale.append(ws)
        if stale:
            async with self._lock:
                for ws in stale:
                    self._connections.discard(ws)

    async def publish(self, event_type: str, data: dict[str, Any]) -> None:
        """Broadcast an event (`transaction_scored`, `alert_created`, `alert_reviewed`, `metrics_tick`)."""
        message = json.dumps({"type": event_type, "data": data}, default=str)
        if self._redis_client is not None:
            try:
                await self._redis_client.publish("upi_fraudwatch_events", message)
                return
            except Exception:
                pass
        await self._send_raw_to_local(message)

    def should_emit_metrics_tick(self) -> bool:
        """Throttle metrics_tick broadcasts to ~1/sec."""
        now = time.monotonic()
        if now - self._last_metrics_tick >= self._metrics_interval_sec:
            self._last_metrics_tick = now
            return True
        return False
