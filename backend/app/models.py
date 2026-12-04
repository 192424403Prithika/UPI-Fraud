"""SQLAlchemy 2 ORM models matching the UPI FraudWatch relational schema."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


class Transaction(Base):
    """Scored UPI transaction record with extracted features and Bayes probabilities."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_txn_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    user_ref: Mapped[str] = mapped_column(String(128), nullable=False, index=True)  # HMAC-SHA256 hash
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    amount_inr: Mapped[float] = mapped_column(Float, nullable=False)
    lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    region: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)

    distance_from_last_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    time_since_last_min: Mapped[float] = mapped_column(Float, default=60.0, nullable=False)
    speed_kmph: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    region_changed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    hour: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    time_bucket: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    amount_bin: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    speed_bin: Mapped[str] = mapped_column(String(16), nullable=False, index=True)

    p_time: Mapped[float] = mapped_column(Float, nullable=False)
    p_amount: Mapped[float] = mapped_column(Float, nullable=False)
    p_location: Mapped[float] = mapped_column(Float, nullable=False)
    p_joint: Mapped[float] = mapped_column(Float, nullable=False)

    llr_time: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    llr_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    llr_location: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    risk_score: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    risk_class: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="api", index=True)
    label: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)  # 0=Legit, 1=Fraud
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    alert: Mapped[Alert | None] = relationship("Alert", back_populates="transaction", uselist=False)

    __table_args__ = (
        Index("ix_txn_source_created", "source", "created_at"),
        Index("ix_txn_label_risk", "label", "risk_class"),
    )


class Alert(Base):
    """Alert generated for Suspicious or Potentially Fraudulent transactions."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    transaction_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("transactions.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), default="open", nullable=False, index=True
    )  # open | confirmed_fraud | false_alarm
    reviewed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    transaction: Mapped[Transaction] = relationship("Transaction", back_populates="alert")


class ModelCount(Base):
    """Sufficient statistics per (feature, bin, class_label) for Bayesian scoring."""

    __tablename__ = "model_counts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    feature: Mapped[str] = mapped_column(String(32), nullable=False)
    bin: Mapped[str] = mapped_column(String(32), nullable=False)
    class_label: Mapped[int] = mapped_column("class", Integer, nullable=False)  # 0 or 1
    count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        UniqueConstraint("feature", "bin", "class", name="uq_model_counts_feature_bin_class"),
        Index("ix_model_counts_feature", "feature"),
    )


class ClassTotal(Base):
    """Total labelled transaction counts per class (0=Normal, 1=Fraud)."""

    __tablename__ = "class_totals"

    class_label: Mapped[int] = mapped_column("class", Integer, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class ModelVersion(Base):
    """Snapshot of Bayesian counts, priors, and classification thresholds for rollback."""

    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_tag: Mapped[str] = mapped_column(String(64), nullable=False)
    params_json: Mapped[str] = mapped_column(Text, nullable=False)
    thresholds_json: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str] = mapped_column(String(256), default="", nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class User(Base):
    """Authenticated dashboard user with RBAC role (admin, analyst, viewer)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="viewer", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class UserState(Base):
    """Last known location and timestamp per hashed user_ref for live speed calculation."""

    __tablename__ = "user_state"

    user_ref: Mapped[str] = mapped_column(String(128), primary_key=True)
    last_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_lon: Mapped[float | None] = mapped_column(Float, nullable=True)
    last_region: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)
    last_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AppSetting(Base):
    """Key-value persistent settings (active risk thresholds, etc.)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ApiKeyRecord(Base):
    """Managed API keys for ingestion endpoint authentication."""

    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[str] = mapped_column(String(128), default="system", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    """Immutable audit trail for analyst label updates and admin threshold/model changes."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_email: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
