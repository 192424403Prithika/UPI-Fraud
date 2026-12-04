"""Application configuration and mathematical constants for UPI FraudWatch."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Environment-backed runtime settings."""

    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR.parent / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "UPI FraudWatch"
    APP_TAGLINE: str = (
        "A Conditional Probability Approach to Identifying Fraudulent UPI Transactions "
        "Based on Transaction Time, Amount and Location Patterns"
    )
    ENV: str = "development"

    DATABASE_URL: str = f"sqlite+aiosqlite:///{(BASE_DIR / 'upi_fraudwatch.db').as_posix()}"
    REDIS_URL: str = ""

    JWT_SECRET: str = "dev-only-change-me-super-secret-jwt-key-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 1440

    INGEST_API_KEY: str = "dev-ingest-api-key-change-me"
    USER_HMAC_SECRET: str = "dev-hmac-secret-change-me"

    DEFAULT_ADMIN_EMAIL: str = "admin@fraudwatch.local"
    DEFAULT_ADMIN_PASSWORD: str = "AdminPass123!"

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    CORS_ORIGIN_REGEX: str = ""

    RATE_LIMIT_INGEST_PER_MIN: int = 12000
    RATE_LIMIT_LOGIN_PER_MIN: int = 30

    LAPLACE_ALPHA: float = 1.0
    DEFAULT_SUSPICIOUS_THRESHOLD: float = 10.0
    DEFAULT_FRAUDULENT_THRESHOLD: float = 30.0
    DEFAULT_BINARY_THRESHOLD: float = 0.30
    RANDOM_SEED: int = 42

    INGEST_QUEUE_MAXSIZE: int = 5000
    METRICS_TICK_INTERVAL_SEC: float = 1.0

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _clean_cors(cls, v: str) -> str:
        return str(v).strip()

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()


# ---------------------------------------------------------------------------
# Feature Discretization Constants (shared by seed, engine, and analytics)
# ---------------------------------------------------------------------------
NIGHT_HOURS: tuple[int, ...] = (0, 1, 2, 3, 4, 5)
MORNING_HOURS: tuple[int, ...] = (6, 7, 8, 9, 10, 11)
AFTERNOON_HOURS: tuple[int, ...] = (12, 13, 14, 15, 16, 17)
EVENING_HOURS: tuple[int, ...] = (18, 19, 20, 21, 22, 23)

# Hour buckets 0..23 used by the Bayes engine (0-5 represent Night risk window)
TIME_BUCKETS: list[str] = [f"{h:02d}" for h in range(24)]
TIME_OF_DAY_BUCKETS: list[str] = ["Night", "Morning", "Afternoon", "Evening"]

AMOUNT_BIN_EDGES: list[float] = [0.0, 500.0, 1000.0, 2000.0, 5000.0, 10000.0, float("inf")]
AMOUNT_BIN_LABELS: list[str] = ["<=0.5", "0.5-1", "1-2", "2-5", "5-10", ">10"]

SPEED_BIN_EDGES: list[float] = [-0.001, 100.0, 300.0, 900.0, float("inf")]
SPEED_BIN_LABELS: list[str] = ["<100", "100-300", "300-900", ">900"]

RISK_NORMAL: str = "Normal"
RISK_SUSPICIOUS: str = "Suspicious"
RISK_FRAUDULENT: str = "Potentially Fraudulent"

EVAL_THRESHOLDS: list[float] = [0.5, 0.3, 0.2, 0.1]

# Synthetic seed distribution assumptions (Section 5)
SEED_N_TRANSACTIONS: int = 100_000
SEED_N_USERS: int = 5_000
SEED_FRAUD_RATE: float = 0.0105
RANDOM_SEED: int = 42

LEGIT_HOUR_WEIGHTS: tuple[float, ...] = (
    0.0040, 0.0030, 0.0025, 0.0025, 0.0035, 0.0080,  # 00-05
    0.0250, 0.0400, 0.0550, 0.0650, 0.0700, 0.0720,  # 06-11
    0.0750, 0.0700, 0.0650, 0.0600, 0.0600, 0.0650,  # 12-17
    0.0700, 0.0720, 0.0650, 0.0500, 0.0350, 0.0225,  # 18-23
)
FRAUD_HOUR_WEIGHTS: tuple[float, ...] = (
    0.0950, 0.0720, 0.0600, 0.0600, 0.0830, 0.1400,  # 00-05 (~20% fraud rate/hr)
    0.0320, 0.0460, 0.0620, 0.0680, 0.0250, 0.0250,  # 06-11 (6-9 ~1-1.5%)
    0.0240, 0.0230, 0.0220, 0.0210, 0.0210, 0.0220,  # 12-17 (~0.3-0.5%)
    0.0240, 0.0240, 0.0220, 0.0170, 0.0130, 0.0090,  # 18-23 (~0.3-0.5%)
)

LEGIT_AMOUNT_BIN_PROBS: tuple[float, ...] = (0.160, 0.290, 0.320, 0.200, 0.025, 0.005)
FRAUD_AMOUNT_BIN_PROBS: tuple[float, ...] = (0.005, 0.035, 0.120, 0.345, 0.280, 0.215)

LEGIT_SPEED_BIN_PROBS: tuple[float, ...] = (0.850, 0.110, 0.025, 0.015)
FRAUD_SPEED_BIN_PROBS: tuple[float, ...] = (0.450, 0.052, 0.233, 0.265)

AMOUNT_BIN_RANGES_INR: list[tuple[float, float]] = [
    (50.0, 500.0),
    (500.01, 1000.0),
    (1000.01, 2000.0),
    (2000.01, 5000.0),
    (5000.01, 10000.0),
    (10000.01, 50000.0),
]
SPEED_BIN_RANGES_KMPH: list[tuple[float, float]] = [
    (0.0, 99.9),
    (100.0, 299.9),
    (300.0, 899.9),
    (900.0, 2500.0),
]

CITY_COORDS: list[tuple[str, float, float]] = [
    ("Mumbai", 19.0760, 72.8777),
    ("Delhi", 28.6139, 77.2090),
    ("Bengaluru", 12.9716, 77.5946),
    ("Hyderabad", 17.3850, 78.4867),
    ("Chennai", 13.0827, 80.2707),
    ("Kolkata", 22.5726, 88.3639),
    ("Pune", 18.5204, 73.8567),
    ("Ahmedabad", 23.0225, 72.5714),
    ("Jaipur", 26.9124, 75.7873),
    ("Lucknow", 26.8467, 80.9462),
]

os.environ.setdefault("TZ", "UTC")
