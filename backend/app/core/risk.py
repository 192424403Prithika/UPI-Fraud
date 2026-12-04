"""Risk score mapping, 3-tier classification, and threshold suggestion."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import f1_score, precision_score, recall_score

from app.config import RISK_FRAUDULENT, RISK_NORMAL, RISK_SUSPICIOUS


def compute_risk_score(p_joint: float) -> float:
    """Convert joint posterior P(F | T, A, L) to a 0-100 risk score."""
    return round(max(0.0, min(100.0, float(p_joint) * 100.0)), 2)


def classify_risk(
    risk_score: float,
    suspicious_threshold: float = 10.0,
    fraudulent_threshold: float = 30.0,
) -> str:
    """Classify a 0-100 risk score into Normal / Suspicious / Potentially Fraudulent."""
    if risk_score >= fraudulent_threshold:
        return RISK_FRAUDULENT
    if risk_score >= suspicious_threshold:
        return RISK_SUSPICIOUS
    return RISK_NORMAL


def suggest_optimal_thresholds(
    y_true: list[int] | np.ndarray,
    p_joints: list[float] | np.ndarray,
    fp_cost: float = 1.0,
    fn_cost: float = 10.0,
) -> dict[str, Any]:
    """Suggest Suspicious and Potentially Fraudulent thresholds on labelled data.

    - Upper threshold maximizes F1 (and reports cost-weighted utility).
    - Lower threshold captures high recall without excessive false-alarm rate.
    """
    y = np.asarray(y_true, dtype=np.int64)
    probs = np.asarray(p_joints, dtype=np.float64)
    if len(y) == 0 or len(np.unique(y)) < 2:
        return {
            "suspicious_threshold": 10.0,
            "fraudulent_threshold": 30.0,
            "best_f1": 0.0,
            "candidates": [],
        }

    scores = probs * 100.0
    candidates = [5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 60.0]
    results: list[dict[str, float]] = []
    best_upper = 30.0
    best_f1 = -1.0

    for cut in candidates:
        preds = (scores >= cut).astype(np.int64)
        prec = float(precision_score(y, preds, zero_division=0))
        rec = float(recall_score(y, preds, zero_division=0))
        f1 = float(f1_score(y, preds, zero_division=0))
        fp = int(((preds == 1) & (y == 0)).sum())
        fn = int(((preds == 0) & (y == 1)).sum())
        total_cost = fp * fp_cost + fn * fn_cost
        results.append(
            {
                "threshold_score": cut,
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1": round(f1, 4),
                "total_cost": round(total_cost, 2),
            }
        )
        if f1 > best_f1:
            best_f1 = f1
            best_upper = cut

    lower_candidates = [c for c in [5.0, 10.0, 15.0, 20.0] if c < best_upper]
    best_lower = lower_candidates[0] if lower_candidates else max(2.0, best_upper / 2.0)
    best_lower_util = -1e9
    for cut in lower_candidates:
        flagged = (scores >= cut).astype(np.int64)
        rec = float(recall_score(y, flagged, zero_division=0))
        alert_rate = float(flagged.mean())
        util = rec - 2.0 * max(0.0, alert_rate - 0.05)
        if util > best_lower_util:
            best_lower_util = util
            best_lower = cut

    return {
        "suspicious_threshold": float(best_lower),
        "fraudulent_threshold": float(best_upper),
        "best_f1": round(best_f1, 4),
        "candidates": results,
    }
