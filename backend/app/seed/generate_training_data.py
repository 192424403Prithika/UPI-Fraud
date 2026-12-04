"""Synthetic UPI training dataset generator, DB seeder, and 70/30 offline benchmark.

Usage:
    python -m app.seed.generate_training_data --seed-db
    python -m app.seed.generate_training_data --benchmark
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sqlalchemy import delete, func, select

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
    SEED_FRAUD_RATE,
    SEED_N_TRANSACTIONS,
    SEED_N_USERS,
    SPEED_BIN_LABELS,
    SPEED_BIN_RANGES_KMPH,
    get_settings,
)
from app.core.bayes import FEATURE_CATEGORIES, BayesFraudModel
from app.core.evaluation import compute_threshold_comparison
from app.core.features import get_amount_bin, get_hour_bucket, get_speed_bin, hash_user_ref
from app.core.online_update import save_model_version_snapshot
from app.db import AsyncSessionLocal, init_db
from app.models import ClassTotal, ModelCount, Transaction


def _norm(w: tuple[float, ...]) -> np.ndarray:
    arr = np.asarray(w, dtype=np.float64)
    return arr / arr.sum()


def generate_synthetic_dataframe(
    n_transactions: int = SEED_N_TRANSACTIONS,
    n_users: int = SEED_N_USERS,
    fraud_rate: float = SEED_FRAUD_RATE,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Generate realistic synthetic UPI transactions with documented class distributions."""
    rng = np.random.default_rng(seed)
    city_names = [c[0] for c in CITY_COORDS]
    city_lats = np.array([c[1] for c in CITY_COORDS], dtype=np.float64)
    city_lons = np.array([c[2] for c in CITY_COORDS], dtype=np.float64)

    user_city = rng.integers(0, len(CITY_COORDS), size=n_users)
    user_lat = city_lats[user_city] + rng.normal(0.0, 0.05, size=n_users)
    user_lon = city_lons[user_city] + rng.normal(0.0, 0.05, size=n_users)
    user_reg = np.array([city_names[i] for i in user_city])

    tx_user = rng.integers(0, n_users, size=n_transactions)
    labels = rng.binomial(1, fraud_rate, size=n_transactions).astype(np.int64)
    f_mask = labels == 1
    l_mask = ~f_mask
    n_f = int(f_mask.sum())
    n_l = int(l_mask.sum())

    # Hour of day (0-23)
    hours = np.empty(n_transactions, dtype=np.int64)
    hours[l_mask] = rng.choice(24, size=n_l, p=_norm(LEGIT_HOUR_WEIGHTS))
    hours[f_mask] = rng.choice(24, size=n_f, p=_norm(FRAUD_HOUR_WEIGHTS))

    base_dt = datetime(2025, 1, 1, tzinfo=UTC)
    days = rng.integers(0, 90, size=n_transactions)
    mins = rng.integers(0, 60, size=n_transactions)
    secs = rng.integers(0, 60, size=n_transactions)
    timestamps = [
        base_dt + timedelta(days=int(d), hours=int(h), minutes=int(m), seconds=int(s))
        for d, h, m, s in zip(days, hours, mins, secs, strict=False)
    ]

    # Amount (INR)
    amt_idx = np.empty(n_transactions, dtype=np.int64)
    amt_idx[l_mask] = rng.choice(len(AMOUNT_BIN_LABELS), size=n_l, p=_norm(LEGIT_AMOUNT_BIN_PROBS))
    amt_idx[f_mask] = rng.choice(len(AMOUNT_BIN_LABELS), size=n_f, p=_norm(FRAUD_AMOUNT_BIN_PROBS))
    amounts = np.empty(n_transactions, dtype=np.float64)
    for idx, (low, high) in enumerate(AMOUNT_BIN_RANGES_INR):
        m = amt_idx == idx
        cnt = int(m.sum())
        if cnt:
            amounts[m] = np.round(np.exp(rng.uniform(math.log(low), math.log(high), size=cnt)), 2)

    # Travel speed (km/h)
    spd_idx = np.empty(n_transactions, dtype=np.int64)
    spd_idx[l_mask] = rng.choice(len(SPEED_BIN_LABELS), size=n_l, p=_norm(LEGIT_SPEED_BIN_PROBS))
    spd_idx[f_mask] = rng.choice(len(SPEED_BIN_LABELS), size=n_f, p=_norm(FRAUD_SPEED_BIN_PROBS))
    speeds = np.empty(n_transactions, dtype=np.float64)
    dists = np.empty(n_transactions, dtype=np.float64)
    dt_mins = np.empty(n_transactions, dtype=np.float64)
    for idx, (low, high) in enumerate(SPEED_BIN_RANGES_KMPH):
        m = spd_idx == idx
        cnt = int(m.sum())
        if not cnt:
            continue
        spd = rng.uniform(max(0.5, low), high, size=cnt)
        dt = rng.uniform(10.0, 60.0, size=cnt) if idx >= 2 else rng.uniform(20.0, 240.0, size=cnt)
        speeds[m] = np.round(spd, 2)
        dt_mins[m] = np.round(dt, 2)
        dists[m] = np.round(spd * (dt / 60.0), 2)

    df = pd.DataFrame(
        {
            "external_txn_id": [f"SEED-{i:06d}" for i in range(1, n_transactions + 1)],
            "raw_user": [f"seed_user_{u:04d}" for u in tx_user],
            "timestamp": timestamps,
            "amount_inr": amounts,
            "lat": np.round(user_lat[tx_user], 5),
            "lon": np.round(user_lon[tx_user], 5),
            "region": user_reg[tx_user],
            "distance_from_last_km": dists,
            "time_since_last_min": dt_mins,
            "speed_kmph": speeds,
            "hour": hours,
            "time_bucket": [get_hour_bucket(int(h)) for h in hours],
            "amount_bin": [get_amount_bin(float(a)) for a in amounts],
            "speed_bin": [get_speed_bin(float(s)) for s in speeds],
            "label": labels,
        }
    )
    return df


def run_offline_benchmark(df: pd.DataFrame | None = None) -> list[dict[str, Any]]:
    """Run 70/30 stratified offline evaluation on synthetic seed data."""
    data = df if df is not None else generate_synthetic_dataframe()
    train_df, test_df = train_test_split(
        data, test_size=0.30, stratify=data["label"], random_state=RANDOM_SEED
    )

    model = BayesFraudModel(alpha=get_settings().LAPLACE_ALPHA)
    feature_counts: list[tuple[str, str, int, int]] = []
    totals = {
        0: int((train_df["label"] == 0).sum()),
        1: int((train_df["label"] == 1).sum()),
    }
    for feat in ("time_bucket", "amount_bin", "speed_bin"):
        ct = pd.crosstab(train_df[feat], train_df["label"])
        for b_val in FEATURE_CATEGORIES[feat]:
            for cls in (0, 1):
                cnt = int(ct.loc[b_val, cls]) if (b_val in ct.index and cls in ct.columns) else 0
                feature_counts.append((feat, b_val, cls, cnt))

    model.load_from_counts(feature_counts, totals)
    probs = [
        model.predict(row.time_bucket, row.amount_bin, row.speed_bin).p_joint
        for row in test_df.itertuples(index=False)
    ]
    results = compute_threshold_comparison(test_df["label"].to_numpy(), probs)
    print(f"\n=== Offline 70/30 Stratified Benchmark (N_test = {len(test_df):,}) ===")
    print("Note: Synthetic training dataset (~1.05% fraud).")
    for r in results:
        print(
            f"Threshold={r['threshold']:.1f} | "
            f"[[{r['tn']:5d}, {r['fp']:4d}], [{r['fn']:4d}, {r['tp']:4d}]] | "
            f"P={r['precision']:.3f} R={r['recall']:.3f} F1={r['f1_score']:.3f} Acc={r['accuracy']:.4f}"
        )
    return results


async def seed_database_from_synthetic(
    sample_txns_to_store: int = 2_500,
    force: bool = False,
) -> dict[str, Any]:
    """Load 100k synthetic sufficient statistics into model_counts/class_totals,
    plus a representative sample of labelled transactions for Analytics & Model Insights.
    """
    await init_db()
    settings = get_settings()

    async with AsyncSessionLocal() as session:
        existing_ct = (await session.execute(select(func.sum(ClassTotal.count)))).scalar() or 0
        if existing_ct > 0 and not force:
            return {"status": "already_seeded", "total_counts": int(existing_ct)}

        df = generate_synthetic_dataframe()
        await session.execute(delete(ModelCount))
        await session.execute(delete(ClassTotal))
        if force:
            await session.execute(delete(Transaction).where(Transaction.source == "seed"))

        totals = {
            0: int((df["label"] == 0).sum()),
            1: int((df["label"] == 1).sum()),
        }
        for cls in (0, 1):
            session.add(ClassTotal(class_label=cls, count=totals[cls]))

        mc_entries: list[tuple[str, str, int, int]] = []
        for feat in ("time_bucket", "amount_bin", "speed_bin"):
            ct = pd.crosstab(df[feat], df["label"])
            for b_val in FEATURE_CATEGORIES[feat]:
                for cls in (0, 1):
                    cnt = int(ct.loc[b_val, cls]) if (b_val in ct.index and cls in ct.columns) else 0
                    session.add(ModelCount(feature=feat, bin=b_val, class_label=cls, count=cnt))
                    mc_entries.append((feat, b_val, cls, cnt))

        # Score and store a stratified sample of transactions so Analytics/ModelInsights have rich labelled data
        model = BayesFraudModel(alpha=settings.LAPLACE_ALPHA)
        model.load_from_counts(mc_entries, totals)

        _, sample_df = train_test_split(
            df, test_size=min(sample_txns_to_store, len(df)), stratify=df["label"], random_state=RANDOM_SEED
        )
        # Hash user refs once per unique synthetic user
        user_hash_cache = {u: hash_user_ref(u) for u in sample_df["raw_user"].unique()}
        txn_objs: list[Transaction] = []
        for row in sample_df.itertuples(index=False):
            pred = model.predict(row.time_bucket, row.amount_bin, row.speed_bin)
            score = round(pred.p_joint * 100.0, 2)
            if score >= settings.DEFAULT_FRAUDULENT_THRESHOLD:
                r_cls = "Potentially Fraudulent"
            elif score >= settings.DEFAULT_SUSPICIOUS_THRESHOLD:
                r_cls = "Suspicious"
            else:
                r_cls = "Normal"
            txn_objs.append(
                Transaction(
                    external_txn_id=row.external_txn_id,
                    user_ref=user_hash_cache[row.raw_user],
                    timestamp=row.timestamp.to_pydatetime() if hasattr(row.timestamp, "to_pydatetime") else row.timestamp,
                    amount_inr=float(row.amount_inr),
                    lat=float(row.lat),
                    lon=float(row.lon),
                    region=str(row.region),
                    distance_from_last_km=float(row.distance_from_last_km),
                    time_since_last_min=float(row.time_since_last_min),
                    speed_kmph=float(row.speed_kmph),
                    region_changed=False,
                    hour=int(row.hour),
                    time_bucket=str(row.time_bucket),
                    amount_bin=str(row.amount_bin),
                    speed_bin=str(row.speed_bin),
                    p_time=pred.p_time,
                    p_amount=pred.p_amount,
                    p_location=pred.p_location,
                    p_joint=pred.p_joint,
                    llr_time=pred.llr_time,
                    llr_amount=pred.llr_amount,
                    llr_location=pred.llr_location,
                    risk_score=score,
                    risk_class=r_cls,
                    source="seed",
                    label=int(row.label),
                    latency_ms=0.05,
                )
            )
        session.add_all(txn_objs)
        await session.commit()

        await save_model_version_snapshot(
            session,
            model,
            thresholds={
                "suspicious_threshold": settings.DEFAULT_SUSPICIOUS_THRESHOLD,
                "fraudulent_threshold": settings.DEFAULT_FRAUDULENT_THRESHOLD,
                "binary_threshold": settings.DEFAULT_BINARY_THRESHOLD,
            },
            created_by="seed",
            notes=f"Initial synthetic training counts ({len(df):,} transactions)",
        )

    return {
        "status": "seeded",
        "total_training_counts": len(df),
        "fraud_count": totals[1],
        "normal_count": totals[0],
        "stored_sample_transactions": len(sample_df),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="UPI FraudWatch Seed & Benchmark CLI")
    parser.add_argument("--seed-db", action="store_true", help="Load 100k counts into DB")
    parser.add_argument("--force", action="store_true", help="Force re-seed even if counts exist")
    parser.add_argument("--benchmark", action="store_true", help="Run 70/30 offline evaluation")
    args = parser.parse_args()

    if args.benchmark or not args.seed_db:
        run_offline_benchmark()
    if args.seed_db:
        res = asyncio.run(seed_database_from_synthetic(force=args.force))
        print("\nSeed result:", json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
