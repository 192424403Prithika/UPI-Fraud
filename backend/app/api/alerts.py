"""Alerts queue and analyst feedback review endpoints (triggers online Bayes update)."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_roles
from app.core.online_update import apply_online_label_update
from app.db import get_db
from app.models import Alert, AuditLog, Transaction, User
from app.schemas import AlertOut, AlertReviewRequest, PaginatedAlertsResponse
from app.services.ingest import IngestService

router = APIRouter(prefix="/alerts", tags=["alerts"])


def _get_ingest_service(request: Request) -> IngestService:
    return request.app.state.ingest_service


@router.get("", response_model=PaginatedAlertsResponse)
async def list_alerts(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=100, ge=1, le=500),
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PaginatedAlertsResponse:
    filters = []
    if status_filter:
        filters.append(Alert.status == status_filter)

    rows = (
        (
            await session.execute(
                select(Alert)
                .options(selectinload(Alert.transaction))
                .where(*filters)
                .order_by(desc(Alert.id))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    total = (await session.execute(select(func.count(Alert.id)).where(*filters))).scalar() or 0
    open_count = (
        await session.execute(select(func.count(Alert.id)).where(Alert.status == "open"))
    ).scalar() or 0

    return PaginatedAlertsResponse(
        items=[AlertOut.model_validate(a) for a in rows],
        total=int(total),
        open_count=int(open_count),
    )


@router.patch("/{alert_id}", response_model=AlertOut)
async def review_alert(
    alert_id: int,
    body: AlertReviewRequest,
    analyst: User = Depends(require_roles("admin", "analyst")),
    session: AsyncSession = Depends(get_db),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> AlertOut:
    """Confirm Fraud or mark False Alarm, updating Bayesian counts online."""
    alert = (
        await session.execute(
            select(Alert)
            .options(selectinload(Alert.transaction))
            .where(Alert.id == alert_id)
        )
    ).scalar_one_or_none()
    if alert is None or alert.transaction is None:
        raise HTTPException(status_code=404, detail="Alert not found.")

    txn: Transaction = alert.transaction
    prev_label = txn.label
    new_label = 1 if body.status == "confirmed_fraud" else 0

    alert.status = body.status
    alert.reviewed_by = analyst.email
    alert.reviewed_at = datetime.now(UTC)
    alert.notes = body.notes
    txn.label = new_label

    await apply_online_label_update(
        session=session,
        model=ingest_service.model,
        time_bucket=txn.time_bucket,
        amount_bin=txn.amount_bin,
        speed_bin=txn.speed_bin,
        new_label=new_label,
        previous_label=prev_label,
    )

    session.add(
        AuditLog(
            actor_email=analyst.email,
            action="alert_reviewed",
            target_type="alert",
            target_id=str(alert.id),
            details_json=json.dumps(
                {
                    "transaction_id": txn.id,
                    "status": body.status,
                    "previous_label": prev_label,
                    "new_label": new_label,
                    "notes": body.notes,
                }
            ),
        )
    )
    await session.commit()
    await session.refresh(alert)

    open_count = (
        await session.execute(select(func.count(Alert.id)).where(Alert.status == "open"))
    ).scalar() or 0
    await ingest_service.broadcaster.publish(
        "alert_reviewed",
        {
            "alert_id": alert.id,
            "transaction_id": txn.id,
            "status": alert.status,
            "reviewed_by": analyst.email,
            "open_count": int(open_count),
        },
    )
    return AlertOut.model_validate(alert)
