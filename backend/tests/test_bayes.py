"""Unit tests for the Bayesian probability engine, features, and risk classification."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.core.bayes import (
    FEATURE_CATEGORIES,
    BayesFraudModel,
    compute_empirical_conditional_probability,
    worked_example_bayes,
)
from app.core.features import (
    extract_features_for_transaction,
    get_amount_bin,
    get_speed_bin,
    hash_user_ref,
)
from app.core.risk import classify_risk, compute_risk_score


def _build_sample_model(alpha: float = 1.0) -> BayesFraudModel:
    model = BayesFraudModel(alpha=alpha)
    totals = {0: 9895, 1: 105}
    counts: list[tuple[str, str, int, int]] = []

    # Populate hours: 00-05 high fraud share (6*9=54), 06-23 (17*3=51 -> total 105)
    for h in range(24):
        b = f"{h:02d}"
        if h <= 5:
            counts.append(("time_bucket", b, 0, 35))
            counts.append(("time_bucket", b, 1, 9))
        elif h == 6:
            counts.append(("time_bucket", b, 0, 539))
            counts.append(("time_bucket", b, 1, 0))
        else:
            counts.append(("time_bucket", b, 0, 538))
            counts.append(("time_bucket", b, 1, 3))

    # Populate amount bins
    amt_dist = {
        "<=0.5": (1580, 1),
        "0.5-1": (2870, 4),
        "1-2": (3165, 13),
        "2-5": (1980, 36),
        "5-10": (250, 29),
        ">10": (50, 22),
    }
    for b, (c0, c1) in amt_dist.items():
        counts.append(("amount_bin", b, 0, c0))
        counts.append(("amount_bin", b, 1, c1))

    # Populate speed bins
    spd_dist = {
        "<100": (8410, 47),
        "100-300": (1090, 6),
        "300-900": (248, 24),
        ">900": (147, 28),
    }
    for b, (c0, c1) in spd_dist.items():
        counts.append(("speed_bin", b, 0, c0))
        counts.append(("speed_bin", b, 1, c1))

    model.load_from_counts(counts, totals)
    return model


def test_probabilities_in_bounds_and_sum_to_one() -> None:
    model = _build_sample_model(alpha=1.0)
    snap = model.get_params_snapshot()

    p_f = snap["priors"]["fraud"]
    p_n = snap["priors"]["normal"]
    assert 0.0 < p_f < 1.0
    assert 0.0 < p_n < 1.0
    assert pytest.approx(1.0, abs=1e-12) == p_f + p_n

    for feat in FEATURE_CATEGORIES:
        rows = snap["features"][feat]
        sum_f = sum(r["p_given_fraud"] for r in rows)
        sum_n = sum(r["p_given_normal"] for r in rows)
        assert pytest.approx(1.0, abs=1e-12) == sum_f
        assert pytest.approx(1.0, abs=1e-12) == sum_n
        for r in rows:
            assert 0.0 <= r["p_given_fraud"] <= 1.0
            assert 0.0 <= r["p_given_normal"] <= 1.0
            assert 0.0 <= r["p_fraud_given_bin"] <= 1.0

    pred = model.predict("02", ">10", ">900")
    for val in (pred.prior_fraud, pred.p_time, pred.p_amount, pred.p_location, pred.p_joint):
        assert 0.0 <= val <= 1.0


def test_bayes_matches_direct_empirical_conditional_probability() -> None:
    model = _build_sample_model(alpha=0.0)
    snap = model.get_params_snapshot()
    n_total = snap["class_totals"]["normal"] + snap["class_totals"]["fraud"]

    for row in snap["features"]["speed_bin"]:
        c0 = row["normal_count"]
        c1 = row["fraud_count"]
        emp = compute_empirical_conditional_probability(c0 + c1, c1, n_total)
        assert pytest.approx(emp["p_f_given_b"], abs=1e-12) == row["p_fraud_given_bin"]


def test_worked_example_returns_approx_0075() -> None:
    res = worked_example_bayes()
    assert pytest.approx(0.01, abs=1e-12) == res["p_fraud"]
    assert pytest.approx(0.004, abs=1e-12) == res["p_fraud_and_night"]
    assert pytest.approx(0.075, abs=1e-3) == res["p_fraud_given_night"]
    assert pytest.approx(res["p_fraud_given_night"], abs=1e-12) == res["p_fraud_given_night_bayes"]


def test_posterior_rises_with_stronger_fraud_evidence() -> None:
    model = _build_sample_model(alpha=1.0)
    normal_tx = model.predict("14", "<=0.5", "<100")
    night_only = model.predict("02", "<=0.5", "<100")
    night_high_amt = model.predict("02", ">10", "<100")
    all_three = model.predict("02", ">10", ">900")

    assert normal_tx.p_joint < night_only.p_joint < night_high_amt.p_joint < all_three.p_joint
    assert all_three.p_joint > all_three.p_time
    assert all_three.p_joint > all_three.p_amount
    assert all_three.p_joint > all_three.p_location


def test_online_update_shifts_probabilities_in_expected_direction() -> None:
    model = _build_sample_model(alpha=1.0)
    before = model.predict("14", "1-2", "100-300").p_joint

    # Confirming fraud on this pattern must raise P(F | T, A, L)
    for _ in range(5):
        model.increment_observation("14", "1-2", "100-300", label=1, delta=1)
    after_fraud = model.predict("14", "1-2", "100-300").p_joint
    assert after_fraud > before

    # Many false alarms (normal labels) on that same pattern must lower P(F | T, A, L)
    for _ in range(50):
        model.increment_observation("14", "1-2", "100-300", label=0, delta=1)
    after_normal = model.predict("14", "1-2", "100-300").p_joint
    assert after_normal < after_fraud


def test_risk_classification_and_feature_extraction() -> None:
    assert compute_risk_score(0.752) == 75.2
    assert classify_risk(5.0, 10.0, 30.0) == "Normal"
    assert classify_risk(15.0, 10.0, 30.0) == "Suspicious"
    assert classify_risk(30.0, 10.0, 30.0) == "Potentially Fraudulent"

    assert get_amount_bin(400.0) == "<=0.5"
    assert get_amount_bin(1500.0) == "1-2"
    assert get_amount_bin(12000.0) == ">10"
    assert get_speed_bin(50.0) == "<100"
    assert get_speed_bin(500.0) == "300-900"
    assert get_speed_bin(1200.0) == ">900"

    # HMAC user_ref hashing hides raw PII and is deterministic
    h1 = hash_user_ref("alice@upi")
    h2 = hash_user_ref("alice@upi")
    assert h1 == h2 and "alice" not in h1

    # Mumbai to Delhi (~1150 km) in 30 mins -> >2000 km/h impossible travel
    ts = datetime(2025, 3, 1, 2, 30, tzinfo=UTC)
    last_ts = datetime(2025, 3, 1, 2, 0, tzinfo=UTC)
    feat = extract_features_for_transaction(
        timestamp=ts,
        amount_inr=15000.0,
        lat=28.6139,
        lon=77.2090,
        region="Delhi",
        last_lat=19.0760,
        last_lon=72.8777,
        last_region="Mumbai",
        last_timestamp=last_ts,
    )
    assert feat.time_bucket == "02"
    assert feat.amount_bin == ">10"
    assert feat.speed_bin == ">900"
    assert feat.region_changed is True
    assert feat.speed_kmph > 900.0


def test_render_postgres_url_normalization() -> None:
    from app.db import normalize_async_db_url

    assert (
        normalize_async_db_url("postgres://user:pw@host:5432/db?sslmode=require")
        == "postgresql+asyncpg://user:pw@host:5432/db?ssl=require"
    )
    assert (
        normalize_async_db_url("postgresql://user:pw@host/db")
        == "postgresql+asyncpg://user:pw@host/db"
    )
    assert (
        normalize_async_db_url("sqlite+aiosqlite:///./upi_fraudwatch.db")
        == "sqlite+aiosqlite:///./upi_fraudwatch.db"
    )
