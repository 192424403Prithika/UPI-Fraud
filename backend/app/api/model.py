"""Model parameters, threshold tuning, rebuild, rollback, explainability, and API keys."""

from __future__ import annotations

import json
import secrets
from datetime import UTC
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, hash_api_key, require_roles
from app.core.features import extract_features_for_transaction
from app.core.online_update import (
    load_model_from_db,
    rebuild_counts_from_labelled_transactions,
    save_model_version_snapshot,
)
from app.core.risk import classify_risk, compute_risk_score, suggest_optimal_thresholds
from app.db import get_db
from app.models import (
    ApiKeyRecord,
    AppSetting,
    AuditLog,
    ClassTotal,
    ModelCount,
    ModelVersion,
    Transaction,
    User,
)
from app.schemas import ApiKeyCreateRequest, ExplainRequest, ExplainResponse, ThresholdConfig
from app.services.ingest import IngestService

router = APIRouter(prefix="/model", tags=["model"])


def _get_ingest_service(request: Request) -> IngestService:
    return request.app.state.ingest_service


@router.get("/params")
async def get_model_params(
    _user: User = Depends(get_current_user),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> dict[str, Any]:
    snap = ingest_service.model.get_params_snapshot()
    snap["thresholds"] = {
        "suspicious_threshold": ingest_service.suspicious_threshold,
        "fraudulent_threshold": ingest_service.fraudulent_threshold,
        "binary_threshold": ingest_service.binary_threshold,
    }
    return snap


@router.put("/thresholds")
async def update_thresholds(
    body: ThresholdConfig,
    admin: User = Depends(require_roles("admin")),
    session: AsyncSession = Depends(get_db),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> dict[str, Any]:
    payload = body.model_dump()
    setting = await session.get(AppSetting, "thresholds")
    if setting is None:
        session.add(AppSetting(key="thresholds", value_json=json.dumps(payload)))
    else:
        setting.value_json = json.dumps(payload)

    ingest_service.update_thresholds_in_memory(
        body.suspicious_threshold, body.fraudulent_threshold, body.binary_threshold
    )
    session.add(
        AuditLog(
            actor_email=admin.email,
            action="thresholds_updated",
            target_type="app_settings",
            target_id="thresholds",
            details_json=json.dumps(payload),
        )
    )
    await session.commit()
    await save_model_version_snapshot(
        session,
        ingest_service.model,
        thresholds=payload,
        created_by=admin.email,
        notes="Thresholds updated via Settings",
    )
    return {"status": "updated", "thresholds": payload}


@router.post("/suggest-thresholds")
async def suggest_thresholds(
    _user: User = Depends(require_roles("admin", "analyst")),
    session: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    rows = (
        await session.execute(
            select(Transaction.label, Transaction.p_joint).where(Transaction.label.is_not(None))
        )
    ).all()
    y_true = [int(r[0]) for r in rows]
    probs = [float(r[1]) for r in rows]
    return suggest_optimal_thresholds(y_true, probs)


@router.post("/rebuild")
async def rebuild_model(
    admin: User = Depends(require_roles("admin")),
    session: AsyncSession = Depends(get_db),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> dict[str, Any]:
    totals = await rebuild_counts_from_labelled_transactions(session, ingest_service.model)
    session.add(
        AuditLog(
            actor_email=admin.email,
            action="model_rebuilt",
            target_type="model_counts",
            target_id="all",
            details_json=json.dumps(totals),
        )
    )
    await session.commit()
    ver = await save_model_version_snapshot(
        session,
        ingest_service.model,
        thresholds={
            "suspicious_threshold": ingest_service.suspicious_threshold,
            "fraudulent_threshold": ingest_service.fraudulent_threshold,
            "binary_threshold": ingest_service.binary_threshold,
        },
        created_by=admin.email,
        notes="Manual rebuild from labelled transactions",
    )
    return {"status": "rebuilt", "totals": totals, "version_tag": ver.version_tag}


@router.get("/versions")
async def list_model_versions(
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        (await session.execute(select(ModelVersion).order_by(desc(ModelVersion.id)).limit(25)))
        .scalars()
        .all()
    )
    return [
        {
            "id": v.id,
            "version_tag": v.version_tag,
            "thresholds": json.loads(v.thresholds_json),
            "notes": v.notes,
            "created_by": v.created_by,
            "created_at": v.created_at,
        }
        for v in rows
    ]


@router.post("/rollback/{version_id}")
async def rollback_model_version(
    version_id: int,
    admin: User = Depends(require_roles("admin")),
    session: AsyncSession = Depends(get_db),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> dict[str, Any]:
    ver = await session.get(ModelVersion, version_id)
    if ver is None:
        raise HTTPException(status_code=404, detail="Model version not found.")

    params = json.loads(ver.params_json)
    thresholds = json.loads(ver.thresholds_json)

    # Restore class_totals and model_counts from snapshot
    for cls, key in ((0, "normal"), (1, "fraud")):
        ct = await session.get(ClassTotal, cls)
        cnt = int(params["class_totals"][key])
        if ct is None:
            session.add(ClassTotal(class_label=cls, count=cnt))
        else:
            ct.count = cnt

    for feat, rows in params["features"].items():
        for r in rows:
            for cls, k in ((0, "normal_count"), (1, "fraud_count")):
                mc = (
                    await session.execute(
                        select(ModelCount).where(
                            ModelCount.feature == feat,
                            ModelCount.bin == r["bin"],
                            ModelCount.class_label == cls,
                        )
                    )
                ).scalar_one_or_none()
                if mc is None:
                    session.add(
                        ModelCount(
                            feature=feat, bin=r["bin"], class_label=cls, count=int(r[k])
                        )
                    )
                else:
                    mc.count = int(r[k])

    setting = await session.get(AppSetting, "thresholds")
    if setting:
        setting.value_json = json.dumps(thresholds)

    session.add(
        AuditLog(
            actor_email=admin.email,
            action="model_rollback",
            target_type="model_version",
            target_id=str(version_id),
            details_json=json.dumps({"version_tag": ver.version_tag}),
        )
    )
    await session.commit()

    await load_model_from_db(session, ingest_service.model)
    ingest_service.update_thresholds_in_memory(
        thresholds["suspicious_threshold"],
        thresholds["fraudulent_threshold"],
        thresholds.get("binary_threshold", 0.30),
    )
    return {"status": "rolled_back", "version_tag": ver.version_tag, "thresholds": thresholds}


@router.post("/explain", response_model=ExplainResponse)
async def explain_what_if(
    body: ExplainRequest,
    _user: User = Depends(get_current_user),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> ExplainResponse:
    """Instant what-if Bayesian explanation for Check a Transaction page."""
    from datetime import datetime

    ts = datetime.now(UTC).replace(hour=body.hour, minute=0, second=0, microsecond=0)
    feats = extract_features_for_transaction(
        timestamp=ts,
        amount_inr=body.amount_inr,
        explicit_distance_km=body.distance_km,
        explicit_time_min=body.time_since_last_min,
        explicit_speed_kmph=body.speed_kmph,
        explicit_region_changed=body.region_changed,
    )
    pred = ingest_service.model.predict(
        time_bucket=feats.time_bucket,
        amount_bin=feats.amount_bin,
        speed_bin=feats.speed_bin,
    )
    score = compute_risk_score(pred.p_joint)
    r_cls = classify_risk(
        score,
        suspicious_threshold=ingest_service.suspicious_threshold,
        fraudulent_threshold=ingest_service.fraudulent_threshold,
    )
    return ExplainResponse(
        hour=feats.hour,
        time_bucket=feats.time_bucket,
        amount_inr=body.amount_inr,
        amount_bin=feats.amount_bin,
        speed_kmph=feats.speed_kmph,
        speed_bin=feats.speed_bin,
        region_changed=feats.region_changed,
        prior_fraud=pred.prior_fraud,
        p_time=pred.p_time,
        p_amount=pred.p_amount,
        p_location=pred.p_location,
        p_joint=pred.p_joint,
        llr_time=pred.llr_time,
        llr_amount=pred.llr_amount,
        llr_location=pred.llr_location,
        llr_total=pred.llr_total,
        risk_score=score,
        risk_class=r_cls,
    )


@router.get("/api-keys")
async def list_api_keys(
    _admin: User = Depends(require_roles("admin")),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        (await session.execute(select(ApiKeyRecord).order_by(desc(ApiKeyRecord.id))))
        .scalars()
        .all()
    )
    return [
        {
            "id": k.id,
            "name": k.name,
            "key_prefix": k.key_prefix,
            "is_active": k.is_active,
            "created_by": k.created_by,
            "created_at": k.created_at,
        }
        for k in rows
    ]


@router.post("/api-keys", status_code=status.HTTP_201_CREATED)
async def create_api_key(
    body: ApiKeyCreateRequest,
    admin: User = Depends(require_roles("admin")),
    session: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    raw_key = f"fw_{secrets.token_urlsafe(24)}"
    rec = ApiKeyRecord(
        name=body.name.strip(),
        key_prefix=raw_key[:10],
        key_hash=hash_api_key(raw_key),
        created_by=admin.email,
    )
    session.add(rec)
    await session.commit()
    await session.refresh(rec)
    return {
        "id": rec.id,
        "name": rec.name,
        "key_prefix": rec.key_prefix,
        "raw_key": raw_key,  # Shown once upon creation
        "created_at": rec.created_at,
    }


@router.delete("/api-keys/{key_id}")
async def revoke_api_key(
    key_id: int,
    _admin: User = Depends(require_roles("admin")),
    session: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    rec = await session.get(ApiKeyRecord, key_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="API key not found.")
    rec.is_active = False
    await session.commit()
    return {"status": "revoked"}


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = 50,
    _admin: User = Depends(require_roles("admin")),
    session: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        (await session.execute(select(AuditLog).order_by(desc(AuditLog.id)).limit(limit)))
        .scalars()
        .all()
    )
    return [
        {
            "id": a.id,
            "actor_email": a.actor_email,
            "action": a.action,
            "target_type": a.target_type,
            "target_id": a.target_id,
            "details": json.loads(a.details_json),
            "created_at": a.created_at,
        }
        for a in rows
    ]
