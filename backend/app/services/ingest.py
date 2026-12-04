"""Real-time ingestion pipeline: validate -> features -> Bayes score -> store -> broadcast.

Supports both immediate synchronous-response REST ingestion (<50 ms) and a
bounded-queue async batch pipeline capable of >= 200 transactions/sec.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import RISK_FRAUDULENT, RISK_SUSPICIOUS, get_settings
from app.core.bayes import BayesFraudModel
from app.core.features import extract_features_for_transaction, hash_user_ref
from app.core.online_update import apply_online_label_update
from app.core.risk import classify_risk, compute_risk_score
from app.db import AsyncSessionLocal
from app.models import Alert, AppSetting, Transaction, UserState
from app.schemas import BayesExplanation, IngestResponseItem, TransactionIngestItem, TransactionOut
from app.services.broadcaster import Broadcaster


@dataclass(slots=True)
class CachedUserState:
    lat: float | None
    lon: float | None
    region: str
    timestamp: datetime


class IngestService:
    """High-throughput transaction scoring and persistence coordinator."""

    def __init__(self, model: BayesFraudModel, broadcaster: Broadcaster) -> None:
        self.model = model
        self.broadcaster = broadcaster
        self.settings = get_settings()

        # Configurable thresholds cached in memory and synced with AppSetting
        self.suspicious_threshold: float = self.settings.DEFAULT_SUSPICIOUS_THRESHOLD
        self.fraudulent_threshold: float = self.settings.DEFAULT_FRAUDULENT_THRESHOLD
        self.binary_threshold: float = self.settings.DEFAULT_BINARY_THRESHOLD

        # Bounded queue for backpressure + worker task
        self.queue: asyncio.Queue[TransactionIngestItem] = asyncio.Queue(
            maxsize=self.settings.INGEST_QUEUE_MAXSIZE
        )
        self._worker_task: asyncio.Task[None] | None = None
        self._db_write_lock = asyncio.Lock()

        # In-memory user_state cache and rolling latency / throughput windows
        self._user_cache: dict[str, CachedUserState] = {}
        self._seen_txn_ids: deque[str] = deque(maxlen=25_000)
        self._seen_txn_set: set[str] = set()
        self._latencies_ms: deque[float] = deque(maxlen=2_000)
        self._scored_timestamps: deque[float] = deque(maxlen=20_000)
        self.simulator_running: bool = False

    async def start(self) -> None:
        """Load thresholds from DB and start background batch worker."""
        async with AsyncSessionLocal() as session:
            setting = await session.get(AppSetting, "thresholds")
            if setting:
                data = json.loads(setting.value_json)
                self.suspicious_threshold = float(data.get("suspicious_threshold", 10.0))
                self.fraudulent_threshold = float(data.get("fraudulent_threshold", 30.0))
                self.binary_threshold = float(data.get("binary_threshold", 0.30))
            else:
                session.add(
                    AppSetting(
                        key="thresholds",
                        value_json=json.dumps(
                            {
                                "suspicious_threshold": self.suspicious_threshold,
                                "fraudulent_threshold": self.fraudulent_threshold,
                                "binary_threshold": self.binary_threshold,
                            }
                        ),
                    )
                )
                await session.commit()

        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._queue_worker())

    async def stop(self) -> None:
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

    def update_thresholds_in_memory(
        self, suspicious: float, fraudulent: float, binary: float
    ) -> None:
        self.suspicious_threshold = float(suspicious)
        self.fraudulent_threshold = float(fraudulent)
        self.binary_threshold = float(binary)

    def get_live_perf_stats(self) -> dict[str, float]:
        """Return p95 scoring latency (ms) and recent transactions/min."""
        now = time.monotonic()
        while self._scored_timestamps and (now - self._scored_timestamps[0]) > 60.0:
            self._scored_timestamps.popleft()
        txns_per_min = float(len(self._scored_timestamps))

        if not self._latencies_ms:
            return {"avg_latency_ms": 0.0, "p95_latency_ms": 0.0, "txns_per_min": txns_per_min}

        arr = np.asarray(self._latencies_ms, dtype=np.float64)
        return {
            "avg_latency_ms": round(float(arr.mean()), 3),
            "p95_latency_ms": round(float(np.percentile(arr, 95)), 3),
            "txns_per_min": txns_per_min,
        }

    def _remember_txn_id(self, ext_id: str) -> bool:
        """Return True if ext_id is new; False if duplicate in recent cache."""
        if ext_id in self._seen_txn_set:
            return False
        if len(self._seen_txn_ids) == self._seen_txn_ids.maxlen:
            evicted = self._seen_txn_ids.popleft()
            self._seen_txn_set.discard(evicted)
        self._seen_txn_ids.append(ext_id)
        self._seen_txn_set.add(ext_id)
        return True

    def _score_item_in_memory(
        self,
        item: TransactionIngestItem,
        prev_state: CachedUserState | None,
    ) -> tuple[Transaction, BayesExplanation, CachedUserState, float]:
        """Extract features and run Bayes scoring (<1 ms CPU)."""
        t_start = time.perf_counter()
        hashed_user = hash_user_ref(item.user_ref)
        ts = item.timestamp if item.timestamp.tzinfo else item.timestamp.replace(tzinfo=UTC)
        region = item.region or "Unknown"

        feats = extract_features_for_transaction(
            timestamp=ts,
            amount_inr=item.amount,
            lat=item.lat,
            lon=item.lon,
            region=region,
            last_lat=prev_state.lat if prev_state else None,
            last_lon=prev_state.lon if prev_state else None,
            last_region=prev_state.region if prev_state else None,
            last_timestamp=prev_state.timestamp if prev_state else None,
            explicit_distance_km=item.distance_km,
            explicit_time_min=item.time_since_last_min,
            explicit_speed_kmph=item.speed_kmph,
        )

        pred = self.model.predict(
            time_bucket=feats.time_bucket,
            amount_bin=feats.amount_bin,
            speed_bin=feats.speed_bin,
        )
        risk_score = compute_risk_score(pred.p_joint)
        risk_class = classify_risk(
            risk_score,
            suspicious_threshold=self.suspicious_threshold,
            fraudulent_threshold=self.fraudulent_threshold,
        )
        latency_ms = round((time.perf_counter() - t_start) * 1000.0, 3)

        txn = Transaction(
            external_txn_id=item.transaction_id,
            user_ref=hashed_user,
            timestamp=ts,
            amount_inr=float(item.amount),
            lat=item.lat,
            lon=item.lon,
            region=region,
            distance_from_last_km=feats.distance_from_last_km,
            time_since_last_min=feats.time_since_last_min,
            speed_kmph=feats.speed_kmph,
            region_changed=feats.region_changed,
            hour=feats.hour,
            time_bucket=feats.time_bucket,
            amount_bin=feats.amount_bin,
            speed_bin=feats.speed_bin,
            p_time=pred.p_time,
            p_amount=pred.p_amount,
            p_location=pred.p_location,
            p_joint=pred.p_joint,
            llr_time=pred.llr_time,
            llr_amount=pred.llr_amount,
            llr_location=pred.llr_location,
            risk_score=risk_score,
            risk_class=risk_class,
            source=item.source,
            label=item.label,
            latency_ms=latency_ms,
        )
        explanation = BayesExplanation(
            prior_fraud=pred.prior_fraud,
            p_time=pred.p_time,
            p_amount=pred.p_amount,
            p_location=pred.p_location,
            p_joint=pred.p_joint,
            llr_time=pred.llr_time,
            llr_amount=pred.llr_amount,
            llr_location=pred.llr_location,
            llr_total=pred.llr_total,
            time_bucket=feats.time_bucket,
            amount_bin=feats.amount_bin,
            speed_bin=feats.speed_bin,
            region_changed=feats.region_changed,
        )
        new_state = CachedUserState(lat=item.lat, lon=item.lon, region=region, timestamp=ts)
        return txn, explanation, new_state, latency_ms

    async def ingest_batch_direct(
        self,
        items: list[TransactionIngestItem],
        session: AsyncSession,
    ) -> tuple[list[IngestResponseItem], int]:
        """Validate, deduplicate, score, persist, and broadcast a batch of transactions."""
        duplicates = 0
        staged: list[tuple[Transaction, BayesExplanation, CachedUserState, str]] = []

        async with self._db_write_lock:
            # Check DB duplicates in one query
            ext_ids = [it.transaction_id for it in items]
            existing_rows = (
                await session.execute(
                    select(Transaction.external_txn_id).where(
                        Transaction.external_txn_id.in_(ext_ids)
                    )
                )
            ).scalars().all()
            existing_set = set(existing_rows)

            # Preload user_state rows for users not yet in memory cache
            missing_hashes: list[str] = []
            hashed_map: dict[str, str] = {}
            for it in items:
                h = hash_user_ref(it.user_ref)
                hashed_map[it.user_ref] = h
                if h not in self._user_cache:
                    missing_hashes.append(h)

            if missing_hashes:
                us_rows = (
                    await session.execute(
                        select(UserState).where(UserState.user_ref.in_(set(missing_hashes)))
                    )
                ).scalars().all()
                for us in us_rows:
                    self._user_cache[us.user_ref] = CachedUserState(
                        lat=us.last_lat,
                        lon=us.last_lon,
                        region=us.last_region,
                        timestamp=us.last_timestamp,
                    )

            batch_seen: set[str] = set()
            for it in items:
                if it.transaction_id in existing_set or it.transaction_id in batch_seen:
                    duplicates += 1
                    continue
                batch_seen.add(it.transaction_id)
                self._remember_txn_id(it.transaction_id)

                u_hash = hashed_map[it.user_ref]
                prev_state = self._user_cache.get(u_hash)
                txn, explanation, new_state, latency_ms = self._score_item_in_memory(it, prev_state)
                self._user_cache[u_hash] = new_state
                self._latencies_ms.append(latency_ms)
                self._scored_timestamps.append(time.monotonic())

                session.add(txn)
                staged.append((txn, explanation, new_state, u_hash))

            if not staged:
                return [], duplicates

            await session.flush()  # Assigns txn.id in one round-trip

            alerts_map: dict[int, Alert] = {}
            for txn, _exp, new_state, u_hash in staged:
                if txn.risk_class in (RISK_SUSPICIOUS, RISK_FRAUDULENT):
                    alert = Alert(transaction_id=txn.id, status="open")
                    session.add(alert)
                    alerts_map[txn.id] = alert

                # Upsert user_state
                us_obj = await session.get(UserState, u_hash)
                if us_obj is None:
                    session.add(
                        UserState(
                            user_ref=u_hash,
                            last_lat=new_state.lat,
                            last_lon=new_state.lon,
                            last_region=new_state.region,
                            last_timestamp=new_state.timestamp,
                        )
                    )
                else:
                    us_obj.last_lat = new_state.lat
                    us_obj.last_lon = new_state.lon
                    us_obj.last_region = new_state.region
                    us_obj.last_timestamp = new_state.timestamp

                # If verified label arrived via API, apply online model update
                if txn.label is not None:
                    await apply_online_label_update(
                        session,
                        self.model,
                        txn.time_bucket,
                        txn.amount_bin,
                        txn.speed_bin,
                        int(txn.label),
                    )

            await session.commit()

        # Broadcast outside DB lock
        responses: list[IngestResponseItem] = []
        for txn, explanation, _ns, _uh in staged:
            txn_out = TransactionOut.model_validate(txn)
            alert_obj = alerts_map.get(txn.id)
            alert_id = alert_obj.id if alert_obj is not None else None
            responses.append(
                IngestResponseItem(
                    transaction=txn_out,
                    explanation=explanation,
                    alert_id=alert_id,
                )
            )
            await self.broadcaster.publish(
                "transaction_scored",
                {
                    "transaction": txn_out.model_dump(mode="json"),
                    "explanation": explanation.model_dump(mode="json"),
                    "alert_id": alert_id,
                },
            )
            if alert_obj is not None:
                await self.broadcaster.publish(
                    "alert_created",
                    {
                        "alert_id": alert_obj.id,
                        "transaction_id": txn.id,
                        "external_txn_id": txn.external_txn_id,
                        "risk_score": txn.risk_score,
                        "risk_class": txn.risk_class,
                        "amount_inr": txn.amount_inr,
                        "source": txn.source,
                        "created_at": alert_obj.created_at.isoformat(),
                    },
                )

        if self.broadcaster.should_emit_metrics_tick():
            await self.broadcaster.publish(
                "metrics_tick",
                {
                    **self.get_live_perf_stats(),
                    "simulator_running": self.simulator_running,
                },
            )

        return responses, duplicates

    async def enqueue_transaction(self, item: TransactionIngestItem) -> bool:
        """Push transaction to bounded queue for async batch processing (backpressure)."""
        try:
            self.queue.put_nowait(item)
            return True
        except asyncio.QueueFull:
            return False

    async def _queue_worker(self) -> None:
        """Drain bounded queue in micro-batches for >= 200 tps throughput."""
        while True:
            try:
                first = await self.queue.get()
                batch = [first]
                # Drain up to 49 more ready items or wait up to 40 ms
                deadline = time.monotonic() + 0.04
                while len(batch) < 50:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    try:
                        nxt = await asyncio.wait_for(self.queue.get(), timeout=remaining)
                        batch.append(nxt)
                    except TimeoutError:
                        break

                async with AsyncSessionLocal() as session:
                    await self.ingest_batch_direct(batch, session)
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(0.05)
