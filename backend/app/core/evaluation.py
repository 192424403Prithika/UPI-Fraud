"""Evaluation metrics: confusion matrix, precision, recall, F1, PR curve, error analysis."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
)

from app.config import EVAL_THRESHOLDS


def compute_binary_metrics(
    y_true: list[int] | np.ndarray,
    y_prob: list[float] | np.ndarray,
    threshold: float = 0.30,
) -> dict[str, Any]:
    """Compute confusion matrix and classification metrics at a given threshold."""
    y_arr = np.asarray(y_true, dtype=np.int64)
    p_arr = np.asarray(y_prob, dtype=np.float64)
    if len(y_arr) == 0:
        return {
            "threshold": threshold,
            "total_labelled": 0,
            "tn": 0,
            "fp": 0,
            "fn": 0,
            "tp": 0,
            "accuracy": 0.0,
            "precision": 0.0,
            "recall": 0.0,
            "f1_score": 0.0,
            "pr_auc": 0.0,
            "accuracy_warning": (
                "Accuracy is misleading on imbalanced ~1% fraud data; "
                "use precision, recall, F1, and PR-AUC."
            ),
        }

    preds = (p_arr >= threshold).astype(np.int64)
    cm = confusion_matrix(y_arr, preds, labels=[0, 1])
    tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])

    has_both = len(np.unique(y_arr)) > 1
    pr_auc = float(average_precision_score(y_arr, p_arr)) if has_both else 0.0

    return {
        "threshold": float(threshold),
        "total_labelled": int(len(y_arr)),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "accuracy": round(float(accuracy_score(y_arr, preds)), 4),
        "precision": round(float(precision_score(y_arr, preds, zero_division=0)), 4),
        "recall": round(float(recall_score(y_arr, preds, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_arr, preds, zero_division=0)), 4),
        "pr_auc": round(pr_auc, 4),
        "accuracy_warning": (
            "Accuracy is misleading under severe class imbalance (~1% fraud); "
            "evaluate using Precision, Recall, F1 Score, and PR-AUC."
        ),
    }


def compute_threshold_comparison(
    y_true: list[int] | np.ndarray,
    y_prob: list[float] | np.ndarray,
    thresholds: list[float] | None = None,
) -> list[dict[str, Any]]:
    """Evaluate metrics across [0.5, 0.3, 0.2, 0.1]."""
    thrs = thresholds or list(EVAL_THRESHOLDS)
    return [compute_binary_metrics(y_true, y_prob, t) for t in thrs]


def compute_pr_curve_points(
    y_true: list[int] | np.ndarray,
    y_prob: list[float] | np.ndarray,
    max_points: int = 60,
) -> list[dict[str, float]]:
    """Compute downsampled Precision-Recall curve points for Recharts."""
    y_arr = np.asarray(y_true, dtype=np.int64)
    p_arr = np.asarray(y_prob, dtype=np.float64)
    if len(y_arr) == 0 or len(np.unique(y_arr)) < 2:
        return []

    prec, rec, _ = precision_recall_curve(y_arr, p_arr)
    step = max(1, len(prec) // max_points)
    points = [
        {"recall": round(float(r), 4), "precision": round(float(p), 4)}
        for p, r in zip(prec[::step], rec[::step], strict=False)
    ]
    return points
