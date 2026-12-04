"""Pydantic v2 request and response schemas for UPI FraudWatch API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Auth Schemas
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=128)
    password: str = Field(..., min_length=4, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    id: int
    email: str
    role: Literal["admin", "analyst", "viewer"]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserCreateRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=128)
    password: str = Field(..., min_length=6, max_length=128)
    role: Literal["admin", "analyst", "viewer"] = "analyst"


# ---------------------------------------------------------------------------
# Transaction & Scoring Schemas
# ---------------------------------------------------------------------------
class TransactionIngestItem(BaseModel):
    transaction_id: str = Field(..., min_length=1, max_length=128)
    user_ref: str = Field(..., min_length=1, max_length=128)
    timestamp: datetime
    amount: float = Field(..., gt=0.0, description="Transaction amount in INR")
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    region: str | None = Field(default="Unknown", max_length=64)
    # Optional precomputed movement fields (used when lat/lon unavailable)
    distance_km: float | None = Field(default=None, ge=0.0)
    time_since_last_min: float | None = Field(default=None, gt=0.0)
    speed_kmph: float | None = Field(default=None, ge=0.0)
    source: Literal["api", "simulator", "csv"] = "api"
    label: int | None = Field(default=None, ge=0, le=1)

    @field_validator("region", mode="before")
    @classmethod
    def _default_region(cls, v: str | None) -> str:
        return (v or "Unknown").strip() or "Unknown"


class BatchIngestRequest(BaseModel):
    transactions: list[TransactionIngestItem] = Field(..., min_length=1, max_length=5000)


class BayesExplanation(BaseModel):
    prior_fraud: float
    p_time: float
    p_amount: float
    p_location: float
    p_joint: float
    llr_time: float
    llr_amount: float
    llr_location: float
    llr_total: float
    time_bucket: str
    amount_bin: str
    speed_bin: str
    region_changed: bool


class TransactionOut(BaseModel):
    id: int
    external_txn_id: str
    user_ref: str
    timestamp: datetime
    amount_inr: float
    lat: float | None
    lon: float | None
    region: str
    distance_from_last_km: float
    time_since_last_min: float
    speed_kmph: float
    region_changed: bool
    hour: int
    time_bucket: str
    amount_bin: str
    speed_bin: str
    p_time: float
    p_amount: float
    p_location: float
    p_joint: float
    llr_time: float
    llr_amount: float
    llr_location: float
    risk_score: float
    risk_class: str
    source: str
    label: int | None
    latency_ms: float
    created_at: datetime

    model_config = {"from_attributes": True}


class IngestResponseItem(BaseModel):
    transaction: TransactionOut
    explanation: BayesExplanation
    alert_id: int | None = None


class BatchIngestResponse(BaseModel):
    accepted: int
    duplicates: int
    errors: int
    results: list[IngestResponseItem]


class PaginatedTransactionsResponse(BaseModel):
    items: list[TransactionOut]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------------
# Alerts Schemas
# ---------------------------------------------------------------------------
class AlertOut(BaseModel):
    id: int
    transaction_id: int
    status: Literal["open", "confirmed_fraud", "false_alarm"]
    reviewed_by: str | None
    reviewed_at: datetime | None
    notes: str | None
    created_at: datetime
    transaction: TransactionOut | None = None

    model_config = {"from_attributes": True}


class AlertReviewRequest(BaseModel):
    status: Literal["confirmed_fraud", "false_alarm"]
    notes: str | None = Field(default=None, max_length=1000)


class PaginatedAlertsResponse(BaseModel):
    items: list[AlertOut]
    total: int
    open_count: int


# ---------------------------------------------------------------------------
# Model & Evaluation Schemas
# ---------------------------------------------------------------------------
class ThresholdConfig(BaseModel):
    suspicious_threshold: float = Field(..., ge=0.0, le=100.0)
    fraudulent_threshold: float = Field(..., ge=0.0, le=100.0)
    binary_threshold: float = Field(default=0.30, ge=0.01, le=0.99)

    @field_validator("fraudulent_threshold")
    @classmethod
    def _validate_order(cls, v: float, info: Any) -> float:
        susp = info.data.get("suspicious_threshold", 0.0)
        if v <= susp:
            raise ValueError("fraudulent_threshold must be greater than suspicious_threshold.")
        return v


class ExplainRequest(BaseModel):
    hour: int = Field(..., ge=0, le=23)
    amount_inr: float = Field(..., gt=0.0)
    speed_kmph: float | None = Field(default=None, ge=0.0)
    distance_km: float | None = Field(default=None, ge=0.0)
    time_since_last_min: float | None = Field(default=None, gt=0.0)
    region_changed: bool = False


class ExplainResponse(BaseModel):
    hour: int
    time_bucket: str
    amount_inr: float
    amount_bin: str
    speed_kmph: float
    speed_bin: str
    region_changed: bool
    prior_fraud: float
    p_time: float
    p_amount: float
    p_location: float
    p_joint: float
    llr_time: float
    llr_amount: float
    llr_location: float
    llr_total: float
    risk_score: float
    risk_class: str


class SimulatorConfigRequest(BaseModel):
    rate_per_sec: float = Field(default=10.0, ge=1.0, le=100.0)
    fraud_injection_rate: float = Field(default=0.025, ge=0.0, le=0.5)


class ApiKeyCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=64)
