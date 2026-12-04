"""Metrics, analytics distributions, confusion matrix, and error analysis endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.config import AMOUNT_BIN_LABELS, SPEED_BIN_LABELS
from app.core.evaluation import (
    compute_binary_metrics,
    compute_pr_curve_points,
    compute_threshold_comparison,
)
from app.db import get_db
from app.models import Alert, Transaction, User
from app.services.ingest import IngestService

router = APIRouter(prefix="/metrics", tags=["metrics"])


def _get_ingest_service(request: Request) -> IngestService:
    return request.app.state.ingest_service


@router.get("/summary")
async def metrics_summary(
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> dict[str, Any]:
    total_txns = (await session.execute(select(func.count(Transaction.id)))).scalar() or 0
    avg_score = (await session.execute(select(func.avg(Transaction.risk_score)))).scalar() or 0.0
    flagged_count = (
        await session.execute(
            select(func.count(Transaction.id)).where(Transaction.risk_class != "Normal")
        )
    ).scalar() or 0
    open_alerts = (
        await session.execute(select(func.count(Alert.id)).where(Alert.status == "open"))
    ).scalar() or 0

    labelled_total = (
        await session.execute(
            select(func.count(Transaction.id)).where(Transaction.label.is_not(None))
        )
    ).scalar() or 0
    labelled_fraud = (
        await session.execute(
            select(func.count(Transaction.id)).where(Transaction.label == 1)
        )
    ).scalar() or 0
    fraud_rate_pct = (100.0 * labelled_fraud / labelled_total) if labelled_total else 0.0

    perf = ingest_service.get_live_perf_stats()
    return {
        "total_transactions": int(total_txns),
        "flagged_transactions": int(flagged_count),
        "open_alerts": int(open_alerts),
        "avg_risk_score": round(float(avg_score), 2),
        "labelled_total": int(labelled_total),
        "labelled_fraud": int(labelled_fraud),
        "fraud_rate_pct": round(fraud_rate_pct, 3),
        "avg_latency_ms": perf["avg_latency_ms"],
        "p95_latency_ms": perf["p95_latency_ms"],
        "txns_per_min": perf["txns_per_min"],
        "simulator_running": ingest_service.simulator_running,
    }


@router.get("/timeseries")
async def metrics_timeseries(
    limit: int = Query(default=60, ge=5, le=300),
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return recent volume and alerts bucketed by minute/batch for live chart."""
    rows = (
        (
            await session.execute(
                select(
                    Transaction.id,
                    Transaction.created_at,
                    Transaction.risk_class,
                    Transaction.risk_score,
                )
                .order_by(desc(Transaction.id))
                .limit(limit * 10)
            )
        )
        .all()
    )
    buckets: dict[str, dict[str, Any]] = {}
    for _tid, created_at, r_cls, r_score in reversed(rows):
        key = created_at.strftime("%H:%M:%S")
        if key not in buckets:
            buckets[key] = {"time": key, "volume": 0, "alerts": 0, "avg_score": 0.0, "_sum": 0.0}
        b = buckets[key]
        b["volume"] += 1
        if r_cls != "Normal":
            b["alerts"] += 1
        b["_sum"] += float(r_score)
        b["avg_score"] = round(b["_sum"] / b["volume"], 2)

    series = list(buckets.values())[-limit:]
    for pt in series:
        pt.pop("_sum", None)
    return series


@router.get("/hourly-fraud-rate")
async def hourly_fraud_rate(
    _user: User = Depends(get_current_user),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> list[dict[str, Any]]:
    """Return fraud rate (%) and counts across hours 0-23 from model sufficient statistics."""
    snap = ingest_service.model.get_params_snapshot()
    out = []
    for row in snap["features"]["time_bucket"]:
        c0 = row["normal_count"]
        c1 = row["fraud_count"]
        tot = c0 + c1
        rate = (100.0 * c1 / tot) if tot else 0.0
        out.append(
            {
                "hour": int(row["bin"]),
                "label": f"{int(row['bin']):02d}:00",
                "normal_count": c0,
                "fraud_count": c1,
                "total": tot,
                "fraud_rate_pct": round(rate, 2),
            }
        )
    return out


@router.get("/amount-distribution")
async def amount_distribution(
    _user: User = Depends(get_current_user),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> list[dict[str, Any]]:
    """Return class-wise percentage distribution across the 6 INR thousand bins."""
    snap = ingest_service.model.get_params_snapshot()
    tot_n = max(1, snap["class_totals"]["normal"])
    tot_f = max(1, snap["class_totals"]["fraud"])
    by_bin = {r["bin"]: r for r in snap["features"]["amount_bin"]}
    out = []
    for b in AMOUNT_BIN_LABELS:
        r = by_bin.get(b, {"normal_count": 0, "fraud_count": 0})
        out.append(
            {
                "amount_bin": b,
                "legitimate_pct": round(100.0 * r["normal_count"] / tot_n, 2),
                "fraud_pct": round(100.0 * r["fraud_count"] / tot_f, 2),
                "normal_count": r["normal_count"],
                "fraud_count": r["fraud_count"],
            }
        )
    return out


@router.get("/speed-fraud-rate")
async def speed_fraud_rate(
    _user: User = Depends(get_current_user),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> list[dict[str, Any]]:
    """Return fraud rate (%) by travel speed bin (<100, 100-300, 300-900, >900 km/h)."""
    snap = ingest_service.model.get_params_snapshot()
    by_bin = {r["bin"]: r for r in snap["features"]["speed_bin"]}
    out = []
    for b in SPEED_BIN_LABELS:
        r = by_bin.get(b, {"normal_count": 0, "fraud_count": 0})
        tot = r["normal_count"] + r["fraud_count"]
        rate = (100.0 * r["fraud_count"] / tot) if tot else 0.0
        out.append(
            {
                "speed_bin": b,
                "normal_count": r["normal_count"],
                "fraud_count": r["fraud_count"],
                "total": tot,
                "fraud_rate_pct": round(rate, 2),
            }
        )
    return out


@router.get("/performance")
async def model_performance(
    threshold: float = Query(default=0.30, ge=0.01, le=0.99),
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Compute live confusion matrix, PR curve, threshold table, and FP/FN error analysis."""
    rows = (
        await session.execute(
            select(Transaction)
            .where(Transaction.label.is_not(None))
            .order_by(desc(Transaction.id))
            .limit(10_000)
        )
    ).scalars().all()

    y_true = [int(r.label) for r in rows]
    y_prob = [float(r.p_joint) for r in rows]

    metrics = compute_binary_metrics(y_true, y_prob, threshold=threshold)
    comparison = compute_threshold_comparison(y_true, y_prob)
    pr_curve = compute_pr_curve_points(y_true, y_prob)

    fps = []
    fns = []
    for r in rows:
        pred = 1 if r.p_joint >= threshold else 0
        if r.label == 0 and pred == 1 and len(fps) < 50:
            fps.append(
                {
                    "id": r.id,
                    "external_txn_id": r.external_txn_id,
                    "hour": r.hour,
                    "amount_inr": r.amount_inr,
                    "amount_bin": r.amount_bin,
                    "speed_bin": r.speed_bin,
                    "risk_score": r.risk_score,
                }
            )
        elif r.label == 1 and pred == 0 and len(fns) < 50:
            fns.append(
                {
                    "id": r.id,
                    "external_txn_id": r.external_txn_id,
                    "hour": r.hour,
                    "amount_inr": r.amount_inr,
                    "amount_bin": r.amount_bin,
                    "speed_bin": r.speed_bin,
                    "risk_score": r.risk_score,
                }
            )

    return {
        "metrics": metrics,
        "threshold_comparison": comparison,
        "pr_curve": pr_curve,
        "false_positives": fps,
        "false_negatives": fns,
    }
