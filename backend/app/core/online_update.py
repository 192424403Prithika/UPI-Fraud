"""Online Bayesian count updates, full DB rebuilds, and version snapshots."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.bayes import FEATURE_CATEGORIES, BayesFraudModel
from app.models import ClassTotal, ModelCount, ModelVersion, Transaction


async def load_model_from_db(session: AsyncSession, model: BayesFraudModel) -> None:
    """Hydrate in-memory BayesFraudModel from DB model_counts and class_totals."""
    mc_rows = (await session.execute(select(ModelCount))).scalars().all()
    ct_rows = (await session.execute(select(ClassTotal))).scalars().all()

    feature_counts = [
        (r.feature, r.bin, int(r.class_label), int(r.count)) for r in mc_rows
    ]
    class_totals = {int(r.class_label): int(r.count) for r in ct_rows}
    model.load_from_counts(feature_counts, class_totals)


async def apply_online_label_update(
    session: AsyncSession,
    model: BayesFraudModel,
    time_bucket: str,
    amount_bin: str,
    speed_bin: str,
    new_label: int,
    previous_label: int | None = None,
) -> None:
    """Atomically increment (or adjust if relabeled) model_counts, class_totals, and in-memory model."""
    if previous_label is not None and previous_label == new_label:
        return

    deltas: list[tuple[int, int]] = []
    if previous_label is not None:
        deltas.append((int(previous_label), -1))
    deltas.append((int(new_label), 1))

    for cls, delta in deltas:
        ct = await session.get(ClassTotal, cls)
        if ct is None:
            ct = ClassTotal(class_label=cls, count=max(0, delta))
            session.add(ct)
        else:
            ct.count = max(0, ct.count + delta)

        for feat, b_val in (
            ("time_bucket", time_bucket),
            ("amount_bin", amount_bin),
            ("speed_bin", speed_bin),
        ):
            stmt = select(ModelCount).where(
                ModelCount.feature == feat,
                ModelCount.bin == b_val,
                ModelCount.class_label == cls,
            )
            mc = (await session.execute(stmt)).scalar_one_or_none()
            if mc is None:
                mc = ModelCount(
                    feature=feat,
                    bin=b_val,
                    class_label=cls,
                    count=max(0, delta),
                )
                session.add(mc)
            else:
                mc.count = max(0, mc.count + delta)

        model.increment_observation(
            time_bucket=time_bucket,
            amount_bin=amount_bin,
            speed_bin=speed_bin,
            label=cls,
            delta=delta,
        )


async def rebuild_counts_from_labelled_transactions(
    session: AsyncSession,
    model: BayesFraudModel,
) -> dict[str, int]:
    """Recompute all model_counts and class_totals from labelled rows in transactions."""
    await session.execute(delete(ModelCount))
    await session.execute(delete(ClassTotal))

    ct_stmt = (
        select(Transaction.label, func.count(Transaction.id))
        .where(Transaction.label.is_not(None))
        .group_by(Transaction.label)
    )
    ct_rows = (await session.execute(ct_stmt)).all()
    totals = {0: 0, 1: 0}
    for lbl, cnt in ct_rows:
        totals[int(lbl)] = int(cnt)

    for cls in (0, 1):
        session.add(ClassTotal(class_label=cls, count=totals[cls]))

    mc_entries: list[tuple[str, str, int, int]] = []
    for feat, col_attr in (
        ("time_bucket", Transaction.time_bucket),
        ("amount_bin", Transaction.amount_bin),
        ("speed_bin", Transaction.speed_bin),
    ):
        grouped = (
            await session.execute(
                select(col_attr, Transaction.label, func.count(Transaction.id))
                .where(Transaction.label.is_not(None))
                .group_by(col_attr, Transaction.label)
            )
        ).all()
        counts_map: dict[tuple[str, int], int] = {
            (str(b), int(lbl)): int(cnt) for b, lbl, cnt in grouped
        }
        for b_val in FEATURE_CATEGORIES[feat]:
            for cls in (0, 1):
                c = counts_map.get((b_val, cls), 0)
                session.add(ModelCount(feature=feat, bin=b_val, class_label=cls, count=c))
                mc_entries.append((feat, b_val, cls, c))

    await session.commit()
    model.load_from_counts(mc_entries, totals)
    return {"normal": totals[0], "fraud": totals[1], "total": totals[0] + totals[1]}


async def save_model_version_snapshot(
    session: AsyncSession,
    model: BayesFraudModel,
    thresholds: dict[str, float],
    created_by: str,
    notes: str = "",
) -> ModelVersion:
    """Persist a snapshot of current model parameters and thresholds for rollback."""
    tag = f"v-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
    snapshot = ModelVersion(
        version_tag=tag,
        params_json=json.dumps(model.get_params_snapshot()),
        thresholds_json=json.dumps(thresholds),
        notes=notes,
        created_by=created_by,
    )
    session.add(snapshot)
    await session.commit()
    await session.refresh(snapshot)
    return snapshot
