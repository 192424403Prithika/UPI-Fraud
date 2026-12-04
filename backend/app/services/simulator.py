"""Live UPI transaction simulator using documented synthetic distributions."""

from __future__ import annotations

import asyncio
import math
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import numpy as np

from app.config import (
    AMOUNT_BIN_LABELS,
    AMOUNT_BIN_RANGES_INR,
    CITY_COORDS,
    FRAUD_AMOUNT_BIN_PROBS,
    FRAUD_HOUR_WEIGHTS,
    FRAUD_SPEED_BIN_PROBS,
    LEGIT_AMOUNT_BIN_PROBS,
    LEGIT_HOUR_WEIGHTS,
    LEGIT_SPEED_BIN_PROBS,
    RANDOM_SEED,
    SPEED_BIN_LABELS,
    SPEED_BIN_RANGES_KMPH,
)
from app.schemas import TransactionIngestItem
from app.services.ingest import IngestService


def _norm(w: tuple[float, ...]) -> np.ndarray:
    arr = np.asarray(w, dtype=np.float64)
    return arr / arr.sum()


class SimulatorService:
    """Asyncio background simulator emitting realistic normal & fraudulent UPI traffic."""

    def __init__(self, ingest_service: IngestService) -> None:
        self.ingest_service = ingest_service
        self.running: bool = False
        self.rate_per_sec: float = 10.0
        self.fraud_injection_rate: float = 0.025
        self._task: asyncio.Task[None] | None = None
        self._rng = np.random.default_rng(RANDOM_SEED + 7)

        self._legit_hours = _norm(LEGIT_HOUR_WEIGHTS)
        self._fraud_hours = _norm(FRAUD_HOUR_WEIGHTS)
        self._legit_amt = _norm(LEGIT_AMOUNT_BIN_PROBS)
        self._fraud_amt = _norm(FRAUD_AMOUNT_BIN_PROBS)
        self._legit_spd = _norm(LEGIT_SPEED_BIN_PROBS)
        self._fraud_spd = _norm(FRAUD_SPEED_BIN_PROBS)

        # 500 simulated users with home cities
        self._user_home = [
            CITY_COORDS[int(self._rng.integers(0, len(CITY_COORDS)))]
            for _ in range(500)
        ]
        self.emitted_count: int = 0

    def status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "rate_per_sec": self.rate_per_sec,
            "fraud_injection_rate": self.fraud_injection_rate,
            "emitted_count": self.emitted_count,
            "queue_depth": self.ingest_service.queue.qsize(),
        }

    def configure(self, rate_per_sec: float, fraud_injection_rate: float) -> dict[str, Any]:
        self.rate_per_sec = max(1.0, min(100.0, float(rate_per_sec)))
        self.fraud_injection_rate = max(0.0, min(0.5, float(fraud_injection_rate)))
        return self.status()

    async def start(self) -> dict[str, Any]:
        if self.running:
            return self.status()
        self.running = True
        self.ingest_service.simulator_running = True
        self._task = asyncio.create_task(self._run_loop())
        return self.status()

    async def stop(self) -> dict[str, Any]:
        self.running = False
        self.ingest_service.simulator_running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        return self.status()

    def _generate_one(self) -> TransactionIngestItem:
        is_fraud_like = bool(self._rng.random() < self.fraud_injection_rate)
        user_idx = int(self._rng.integers(0, len(self._user_home)))
        city_name, home_lat, home_lon = self._user_home[user_idx]

        # Sample hour conditional on fraud/legit pattern
        hour = int(
            self._rng.choice(24, p=self._fraud_hours if is_fraud_like else self._legit_hours)
        )
        now = datetime.now(UTC).replace(hour=hour)

        # Sample amount
        amt_bin_idx = int(
            self._rng.choice(
                len(AMOUNT_BIN_LABELS),
                p=self._fraud_amt if is_fraud_like else self._legit_amt,
            )
        )
        low_a, high_a = AMOUNT_BIN_RANGES_INR[amt_bin_idx]
        amount = round(
            math.exp(float(self._rng.uniform(math.log(low_a), math.log(high_a)))), 2
        )

        # Sample travel speed & matching coordinates
        spd_bin_idx = int(
            self._rng.choice(
                len(SPEED_BIN_LABELS),
                p=self._fraud_spd if is_fraud_like else self._legit_spd,
            )
        )
        low_s, high_s = SPEED_BIN_RANGES_KMPH[spd_bin_idx]
        speed = round(float(self._rng.uniform(max(1.0, low_s), high_s)), 2)
        dt_min = round(
            float(self._rng.uniform(10.0, 45.0) if spd_bin_idx >= 2 else self._rng.uniform(25.0, 240.0)),
            2,
        )
        dist_km = round(speed * (dt_min / 60.0), 2)

        # Offset lat/lon around home city
        bearing = float(self._rng.uniform(0.0, 2.0 * math.pi))
        lat = round(home_lat + (dist_km * math.cos(bearing)) / 111.0, 5)
        lon = round(
            home_lon + (dist_km * math.sin(bearing)) / (111.0 * math.cos(math.radians(home_lat))),
            5,
        )

        return TransactionIngestItem(
            transaction_id=f"SIM-{uuid.uuid4().hex[:12].upper()}",
            user_ref=f"sim_user_{user_idx:04d}",
            timestamp=now,
            amount=amount,
            lat=lat,
            lon=lon,
            region=city_name,
            distance_km=dist_km,
            time_since_last_min=dt_min,
            speed_kmph=speed,
            source="simulator",
            label=None,  # Analysts review simulated alerts in real time
        )

    async def _run_loop(self) -> None:
        while self.running:
            try:
                t0 = time.monotonic()
                # Emit in sub-second ticks for smooth streaming
                ticks_per_sec = 5.0 if self.rate_per_sec >= 5.0 else 1.0
                per_tick = max(1, int(round(self.rate_per_sec / ticks_per_sec)))
                sleep_interval = 1.0 / ticks_per_sec

                for _ in range(per_tick):
                    if not self.running:
                        break
                    item = self._generate_one()
                    enqueued = await self.ingest_service.enqueue_transaction(item)
                    if enqueued:
                        self.emitted_count += 1

                elapsed = time.monotonic() - t0
                await asyncio.sleep(max(0.01, sleep_interval - elapsed))
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(0.2)
