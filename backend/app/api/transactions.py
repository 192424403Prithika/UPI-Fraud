"""Transaction ingestion (API key), CSV bulk upload, listing, and detail endpoints."""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_roles, verify_ingest_api_key
from app.db import get_db
from app.models import Transaction, User
from app.schemas import (
    BatchIngestRequest,
    BatchIngestResponse,
    BayesExplanation,
    PaginatedTransactionsResponse,
    TransactionIngestItem,
    TransactionOut,
)
from app.services.ingest import IngestService

router = APIRouter(prefix="/transactions", tags=["transactions"])


def _get_ingest_service(request: Request) -> IngestService:
    return request.app.state.ingest_service


@router.post("/ingest", response_model=BatchIngestResponse)
async def ingest_transactions(
    payload: TransactionIngestItem | BatchIngestRequest | list[TransactionIngestItem],
    _api_key_name: str = Depends(verify_ingest_api_key),
    session: AsyncSession = Depends(get_db),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> BatchIngestResponse:
    """Ingest one or a batch of live UPI transactions via X-API-Key."""
    if isinstance(payload, TransactionIngestItem):
        items = [payload]
    elif isinstance(payload, BatchIngestRequest):
        items = payload.transactions
    else:
        items = payload

    if not items:
        raise HTTPException(status_code=400, detail="Empty transaction payload.")

    results, duplicates = await ingest_service.ingest_batch_direct(items, session)
    if len(items) == 1 and duplicates == 1 and not results:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate transaction_id: {items[0].transaction_id}",
        )

    return BatchIngestResponse(
        accepted=len(results),
        duplicates=duplicates,
        errors=0,
        results=results,
    )


@router.post("/upload-csv", response_model=BatchIngestResponse)
async def upload_csv(
    file: UploadFile = File(...),
    _user: User = Depends(require_roles("admin", "analyst")),
    session: AsyncSession = Depends(get_db),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> BatchIngestResponse:
    """Bulk import UPI transactions from a CSV file (analyst+ role required)."""
    raw_bytes = await file.read()
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))

    items: list[TransactionIngestItem] = []
    errors = 0
    for idx, row in enumerate(reader):
        try:
            txn_id = row.get("transaction_id") or row.get("external_txn_id") or f"CSV-{idx+1:06d}"
            user_ref = row.get("user_ref") or row.get("user_id") or "csv_unknown"
            ts_str = row.get("timestamp") or datetime.now(UTC).isoformat()
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            amount = float(row.get("amount") or row.get("amount_inr") or 0.0)
            if amount <= 0.0:
                errors += 1
                continue
            lat = float(row["lat"]) if row.get("lat") else (float(row["latitude"]) if row.get("latitude") else None)
            lon = float(row["lon"]) if row.get("lon") else (float(row["longitude"]) if row.get("longitude") else None)
            speed = float(row["speed_kmph"]) if row.get("speed_kmph") else None
            lbl_raw = row.get("label") or row.get("is_fraud")
            lbl = int(lbl_raw) if lbl_raw not in (None, "") else None
            items.append(
                TransactionIngestItem(
                    transaction_id=str(txn_id),
                    user_ref=str(user_ref),
                    timestamp=ts,
                    amount=amount,
                    lat=lat,
                    lon=lon,
                    region=row.get("region") or "Unknown",
                    speed_kmph=speed,
                    source="csv",
                    label=lbl,
                )
            )
        except Exception:
            errors += 1

    if not items:
        raise HTTPException(status_code=400, detail="No valid transaction rows found in CSV.")

    # Process in chunks of 500
    all_results = []
    total_dups = 0
    for start in range(0, len(items), 500):
        chunk = items[start : start + 500]
        res, dups = await ingest_service.ingest_batch_direct(chunk, session)
        all_results.extend(res)
        total_dups += dups

    return BatchIngestResponse(
        accepted=len(all_results),
        duplicates=total_dups,
        errors=errors,
        results=all_results[:50],  # Return summary slice to keep HTTP payload compact
    )


@router.get("", response_model=PaginatedTransactionsResponse)
async def list_transactions(
    risk_class: str | None = Query(default=None),
    source: str | None = Query(default=None),
    min_amount: float | None = Query(default=None, ge=0.0),
    max_amount: float | None = Query(default=None, ge=0.0),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PaginatedTransactionsResponse:
    filters = []
    if risk_class:
        filters.append(Transaction.risk_class == risk_class)
    if source:
        filters.append(Transaction.source == source)
    if min_amount is not None:
        filters.append(Transaction.amount_inr >= min_amount)
    if max_amount is not None:
        filters.append(Transaction.amount_inr <= max_amount)
    if start_time is not None:
        filters.append(Transaction.timestamp >= start_time)
    if end_time is not None:
        filters.append(Transaction.timestamp <= end_time)
    if search:
        like = f"%{search.strip()}%"
        filters.append(
            Transaction.external_txn_id.ilike(like) | Transaction.region.ilike(like)
        )

    total = (
        await session.execute(select(func.count(Transaction.id)).where(*filters))
    ).scalar() or 0
    rows = (
        (
            await session.execute(
                select(Transaction)
                .where(*filters)
                .order_by(desc(Transaction.id))
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    return PaginatedTransactionsResponse(
        items=[TransactionOut.model_validate(r) for r in rows],
        total=int(total),
        page=page,
        page_size=page_size,
    )


@router.get("/{txn_id}")
async def get_transaction_detail(
    txn_id: int,
    _user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    ingest_service: IngestService = Depends(_get_ingest_service),
) -> dict:
    txn = await session.get(Transaction, txn_id)
    if txn is None:
        raise HTTPException(status_code=404, detail="Transaction not found.")

    snap = ingest_service.model.get_params_snapshot()
    explanation = BayesExplanation(
        prior_fraud=snap["priors"]["fraud"],
        p_time=txn.p_time,
        p_amount=txn.p_amount,
        p_location=txn.p_location,
        p_joint=txn.p_joint,
        llr_time=txn.llr_time,
        llr_amount=txn.llr_amount,
        llr_location=txn.llr_location,
        llr_total=txn.llr_time + txn.llr_amount + txn.llr_location,
        time_bucket=txn.time_bucket,
        amount_bin=txn.amount_bin,
        speed_bin=txn.speed_bin,
        region_changed=txn.region_changed,
    )
    return {
        "transaction": TransactionOut.model_validate(txn),
        "explanation": explanation,
    }
