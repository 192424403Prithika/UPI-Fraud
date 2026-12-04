"""Core feature extraction for real-time and batch UPI transactions."""

from __future__ import annotations

import hashlib
import hmac
import math
from dataclasses import dataclass
from datetime import UTC, datetime

from app.config import (
    AMOUNT_BIN_EDGES,
    AMOUNT_BIN_LABELS,
    NIGHT_HOURS,
    SPEED_BIN_EDGES,
    SPEED_BIN_LABELS,
    get_settings,
)


def hash_user_ref(raw_user_ref: str) -> str:
    """Irreversibly hash user identifiers with HMAC-SHA256 (never store raw PII)."""
    secret = get_settings().USER_HMAC_SECRET.encode("utf-8")
    digest = hmac.new(secret, raw_user_ref.strip().encode("utf-8"), hashlib.sha256).hexdigest()
    return digest[:32]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in km between two WGS-84 coordinates."""
    earth_radius_km = 6371.0
    lat1_r, lon1_r = math.radians(lat1), math.radians(lon1)
    lat2_r, lon2_r = math.radians(lat2), math.radians(lon2)
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = (
        math.sin(dlat / 2.0) ** 2
        + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon / 2.0) ** 2
    )
    c = 2.0 * math.asin(min(1.0, math.sqrt(a)))
    return earth_radius_km * c


def get_hour_bucket(hour: int) -> str:
    """Return zero-padded 2-digit hour bucket '00'..'23'."""
    h = int(hour) % 24
    return f"{h:02d}"


def get_time_of_day(hour: int) -> str:
    """Group hour 0-23 into Night (0-5), Morning (6-11), Afternoon (12-17), Evening (18-23)."""
    if hour in NIGHT_HOURS:
        return "Night"
    if 6 <= hour <= 11:
        return "Morning"
    if 12 <= hour <= 17:
        return "Afternoon"
    return "Evening"


def get_amount_bin(amount_inr: float) -> str:
    """Discretize INR amount into the 6 configured thousand-rupee bins."""
    for idx in range(len(AMOUNT_BIN_LABELS)):
        low = AMOUNT_BIN_EDGES[idx]
        high = AMOUNT_BIN_EDGES[idx + 1]
        if low < amount_inr <= high:
            return AMOUNT_BIN_LABELS[idx]
    return AMOUNT_BIN_LABELS[0]


def get_speed_bin(speed_kmph: float) -> str:
    """Discretize travel speed (km/h) into <100, 100-300, 300-900, >900."""
    for idx in range(len(SPEED_BIN_LABELS)):
        low = SPEED_BIN_EDGES[idx]
        high = SPEED_BIN_EDGES[idx + 1]
        if low <= speed_kmph <= high:
            return SPEED_BIN_LABELS[idx]
    return SPEED_BIN_LABELS[-1]


@dataclass(slots=True)
class ExtractedFeatures:
    """Extracted discrete & continuous features for a single UPI transaction."""

    hour: int
    time_bucket: str
    time_of_day: str
    amount_bin: str
    distance_from_last_km: float
    time_since_last_min: float
    speed_kmph: float
    speed_bin: str
    region_changed: bool


def extract_features_for_transaction(
    timestamp: datetime,
    amount_inr: float,
    lat: float | None = None,
    lon: float | None = None,
    region: str = "Unknown",
    last_lat: float | None = None,
    last_lon: float | None = None,
    last_region: str | None = None,
    last_timestamp: datetime | None = None,
    explicit_distance_km: float | None = None,
    explicit_time_min: float | None = None,
    explicit_speed_kmph: float | None = None,
    explicit_region_changed: bool | None = None,
) -> ExtractedFeatures:
    """Extract Time, Amount, and Location/Travel-Speed features in <1 ms."""
    ts = timestamp if timestamp.tzinfo else timestamp.replace(tzinfo=UTC)
    hour = int(ts.hour)
    time_bucket = get_hour_bucket(hour)
    time_of_day = get_time_of_day(hour)
    amount_bin = get_amount_bin(float(amount_inr))

    # Region change flag
    if explicit_region_changed is not None:
        region_changed = bool(explicit_region_changed)
    elif last_region and last_region != "Unknown" and region != "Unknown":
        region_changed = last_region.strip().lower() != region.strip().lower()
    else:
        region_changed = False

    # Distance & elapsed time from user's previous transaction
    if explicit_distance_km is not None:
        distance_km = max(0.0, float(explicit_distance_km))
    elif lat is not None and lon is not None and last_lat is not None and last_lon is not None:
        distance_km = max(0.0, haversine_km(last_lat, last_lon, lat, lon))
    else:
        # Fallback when coordinates aren't supplied but region changed
        distance_km = 450.0 if region_changed else 0.0

    if explicit_time_min is not None and explicit_time_min > 0:
        dt_min = float(explicit_time_min)
    elif last_timestamp is not None:
        last_ts = (
            last_timestamp
            if last_timestamp.tzinfo
            else last_timestamp.replace(tzinfo=UTC)
        )
        dt_min = max(0.5, abs((ts - last_ts).total_seconds()) / 60.0)
    else:
        dt_min = 60.0

    if explicit_speed_kmph is not None:
        speed_kmph = max(0.0, float(explicit_speed_kmph))
    else:
        speed_kmph = distance_km / (dt_min / 60.0) if dt_min > 0 else 0.0

    speed_bin = get_speed_bin(speed_kmph)

    return ExtractedFeatures(
        hour=hour,
        time_bucket=time_bucket,
        time_of_day=time_of_day,
        amount_bin=amount_bin,
        distance_from_last_km=round(distance_km, 2),
        time_since_last_min=round(dt_min, 2),
        speed_kmph=round(speed_kmph, 2),
        speed_bin=speed_bin,
        region_changed=region_changed,
    )
