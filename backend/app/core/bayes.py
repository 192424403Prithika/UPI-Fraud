"""Hand-written Bayesian Conditional Probability Engine (core/bayes.py).

Thread-safe in-memory probability engine backed by sufficient statistics
(feature, bin, class, count) and class_totals in the database.

No black-box ML classifiers are used anywhere in this module.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass
from typing import Any

from app.config import (
    AMOUNT_BIN_LABELS,
    SPEED_BIN_LABELS,
    TIME_BUCKETS,
)

FEATURE_TIME = "time_bucket"
FEATURE_AMOUNT = "amount_bin"
FEATURE_LOCATION = "speed_bin"

FEATURE_CATEGORIES: dict[str, list[str]] = {
    FEATURE_TIME: list(TIME_BUCKETS),
    FEATURE_AMOUNT: list(AMOUNT_BIN_LABELS),
    FEATURE_LOCATION: list(SPEED_BIN_LABELS),
}


@dataclass(slots=True)
class BayesPrediction:
    """Full probability breakdown and log-likelihood ratios for one transaction."""

    prior_fraud: float
    p_time: float       # P(F | Time)
    p_amount: float     # P(F | Amount)
    p_location: float   # P(F | Location)
    p_joint: float      # P(F | Time, Amount, Location)
    llr_time: float
    llr_amount: float
    llr_location: float
    llr_total: float


def compute_empirical_conditional_probability(
    count_b: int,
    count_f_and_b: int,
    n_total: int,
) -> dict[str, float]:
    """Compute direct count-based conditional probability P(F | B) = P(F ∩ B) / P(B).

    Formulas:
        P(B)     = n(B) / n(S)
        P(F ∩ B) = n(F ∩ B) / n(S)
        P(F | B) = P(F ∩ B) / P(B), for P(B) > 0
    """
    if n_total <= 0 or count_b <= 0:
        raise ValueError("n_total and count_b must be positive to compute P(F | B).")
    p_b = count_b / n_total                      # P(B) = n(B) / n(S)
    p_f_and_b = count_f_and_b / n_total          # P(F ∩ B) = n(F ∩ B) / n(S)
    p_f_given_b = p_f_and_b / p_b                # P(F | B) = P(F ∩ B) / P(B)
    return {
        "p_b": p_b,
        "p_f_and_b": p_f_and_b,
        "p_f_given_b": p_f_given_b,
    }


def worked_example_bayes(
    n_total: int = 100_000,
    n_fraud: int = 1_000,
    p_night_given_fraud: float = 0.40,
    p_night: float = 0.0535,
) -> dict[str, float]:
    """Reproduce the educational Bayes theorem worked example.

    Given:
        P(F)         = 1,000 / 100,000 = 0.01
        P(Night | F) = 0.40
        P(F ∩ Night) = P(Night | F) * P(F) = 0.40 * 0.01 = 0.004
        P(Night)     = 0.0535
        P(F | Night) = P(F ∩ Night) / P(Night) = 0.004 / 0.0535 ≈ 0.07477 (~0.075)
    """
    p_f = n_fraud / n_total                              # P(F) = n(F) / n(S)
    p_n = 1.0 - p_f                                      # P(N) = 1 - P(F)
    p_f_and_night = p_night_given_fraud * p_f            # P(F ∩ Night) = P(Night|F) * P(F)
    p_f_given_night = p_f_and_night / p_night            # P(F | Night) = P(F ∩ Night) / P(Night)

    # Equivalent Bayes form using Law of Total Probability:
    # P(Night) = P(Night|F)P(F) + P(Night|N)P(N)
    p_night_given_normal = (p_night - p_f_and_night) / p_n
    total_prob_night = p_night_given_fraud * p_f + p_night_given_normal * p_n
    p_f_given_night_bayes = (p_night_given_fraud * p_f) / total_prob_night

    return {
        "p_fraud": p_f,
        "p_night_given_fraud": p_night_given_fraud,
        "p_fraud_and_night": p_f_and_night,
        "p_night": p_night,
        "p_fraud_given_night": p_f_given_night,
        "p_fraud_given_night_bayes": p_f_given_night_bayes,
    }


class BayesFraudModel:
    """Thread-safe Naive Bayes conditional probability fraud scorer."""

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha: float = float(alpha)
        self._lock = threading.RLock()
        self.class_totals: dict[int, int] = {0: 0, 1: 0}
        # counts[feature][bin][class_label] -> int
        self.counts: dict[str, dict[str, dict[int, int]]] = {
            feat: {b: {0: 0, 1: 0} for b in bins}
            for feat, bins in FEATURE_CATEGORIES.items()
        }

    def load_from_counts(
        self,
        feature_counts: list[tuple[str, str, int, int]],
        class_totals: dict[int, int],
    ) -> None:
        """Atomically replace sufficient statistics from DB model_counts & class_totals."""
        with self._lock:
            new_counts: dict[str, dict[str, dict[int, int]]] = {
                feat: {b: {0: 0, 1: 0} for b in bins}
                for feat, bins in FEATURE_CATEGORIES.items()
            }
            for feat, bin_val, cls_label, cnt in feature_counts:
                if feat in new_counts:
                    if bin_val not in new_counts[feat]:
                        new_counts[feat][bin_val] = {0: 0, 1: 0}
                    new_counts[feat][bin_val][int(cls_label)] = int(cnt)

            self.counts = new_counts
            self.class_totals = {
                0: int(class_totals.get(0, 0)),
                1: int(class_totals.get(1, 0)),
            }

    def increment_observation(
        self,
        time_bucket: str,
        amount_bin: str,
        speed_bin: str,
        label: int,
        delta: int = 1,
    ) -> None:
        """Thread-safe online update incrementing sufficient statistics for one labelled txn."""
        cls = int(label)
        if cls not in (0, 1):
            raise ValueError("label must be 0 or 1")
        with self._lock:
            self.class_totals[cls] = max(0, self.class_totals.get(cls, 0) + delta)
            for feat, b_val in (
                (FEATURE_TIME, time_bucket),
                (FEATURE_AMOUNT, amount_bin),
                (FEATURE_LOCATION, speed_bin),
            ):
                if b_val not in self.counts[feat]:
                    self.counts[feat][b_val] = {0: 0, 1: 0}
                self.counts[feat][b_val][cls] = max(
                    0, self.counts[feat][b_val].get(cls, 0) + delta
                )

    def _priors_unlocked(self) -> tuple[float, float]:
        """Compute P(F) = n(F) / n(S) and P(N) = 1 - P(F)."""
        n_normal = self.class_totals.get(0, 0)
        n_fraud = self.class_totals.get(1, 0)
        n_total = n_normal + n_fraud
        if n_total == 0:
            # Cold-start safe fallback prior before seeding
            return 0.0105, 0.9895
        if n_fraud == 0:
            p_f = 1.0 / (n_total + 2.0)
        elif n_normal == 0:
            p_f = (n_total - 1.0) / n_total
        else:
            p_f = n_fraud / n_total                 # P(F) = n(F) / n(S)
        p_n = 1.0 - p_f                             # P(N) = 1 - P(F)
        return p_f, p_n

    def _likelihood_unlocked(self, feature: str, bin_val: str, cls: int) -> float:
        """Compute Laplace-smoothed likelihood:
        P(X = b | C) = (count(X=b, C) + alpha) / (count(C) + alpha * K)
        """
        k = len(self.counts[feature])
        cnt = self.counts[feature].get(bin_val, {}).get(cls, 0)
        total_cls = self.class_totals.get(cls, 0)
        denom = total_cls + self.alpha * k
        if denom <= 0.0:
            return 1.0 / max(1, k)
        prob = (cnt + self.alpha) / denom
        return max(1e-15, min(1.0, prob))

    @staticmethod
    def _single_feature_posterior(
        p_b_given_f: float, p_b_given_n: float, p_f: float, p_n: float
    ) -> float:
        """Single-feature Bayes theorem with Law of Total Probability denominator:
        P(B)   = P(B|F)P(F) + P(B|N)P(N)
        P(F|B) = P(B|F)P(F) / P(B)
        """
        p_b = p_b_given_f * p_f + p_b_given_n * p_n  # Total probability P(B)
        if p_b <= 0.0:
            return p_f
        return (p_b_given_f * p_f) / p_b             # Bayes: P(F|B) = P(B|F)P(F) / P(B)

    def predict(
        self, time_bucket: str, amount_bin: str, speed_bin: str
    ) -> BayesPrediction:
        """Score one transaction using log-space Naive Bayes posterior."""
        with self._lock:
            p_f, p_n = self._priors_unlocked()

            # Class-conditional likelihoods P(X|F) and P(X|N)
            p_t_f = self._likelihood_unlocked(FEATURE_TIME, time_bucket, 1)
            p_t_n = self._likelihood_unlocked(FEATURE_TIME, time_bucket, 0)

            p_a_f = self._likelihood_unlocked(FEATURE_AMOUNT, amount_bin, 1)
            p_a_n = self._likelihood_unlocked(FEATURE_AMOUNT, amount_bin, 0)

            p_l_f = self._likelihood_unlocked(FEATURE_LOCATION, speed_bin, 1)
            p_l_n = self._likelihood_unlocked(FEATURE_LOCATION, speed_bin, 0)

        # Single-feature posteriors: P(F|T), P(F|A), P(F|L)
        p_f_given_t = self._single_feature_posterior(p_t_f, p_t_n, p_f, p_n)
        p_f_given_a = self._single_feature_posterior(p_a_f, p_a_n, p_f, p_n)
        p_f_given_l = self._single_feature_posterior(p_l_f, p_l_n, p_f, p_n)

        # Feature-level log-likelihood ratio contributions for explainability
        # LLR(X) = log(P(X|F) / P(X|N))
        llr_t = math.log(p_t_f) - math.log(p_t_n)
        llr_a = math.log(p_a_f) - math.log(p_a_n)
        llr_l = math.log(p_l_f) - math.log(p_l_n)

        # Combined posterior under conditional independence in log space:
        # log_num_F = log P(F) + log P(T|F) + log P(A|F) + log P(L|F)
        # log_num_N = log P(N) + log P(T|N) + log P(A|N) + log P(L|N)
        # P(F|T,A,L) = exp(log_num_F - m) / (exp(log_num_F - m) + exp(log_num_N - m))
        log_num_f = math.log(p_f) + math.log(p_t_f) + math.log(p_a_f) + math.log(p_l_f)
        log_num_n = math.log(p_n) + math.log(p_t_n) + math.log(p_a_n) + math.log(p_l_n)
        m = max(log_num_f, log_num_n)
        exp_f = math.exp(log_num_f - m)
        exp_n = math.exp(log_num_n - m)
        p_joint = exp_f / (exp_f + exp_n)

        return BayesPrediction(
            prior_fraud=p_f,
            p_time=p_f_given_t,
            p_amount=p_f_given_a,
            p_location=p_f_given_l,
            p_joint=p_joint,
            llr_time=llr_t,
            llr_amount=llr_a,
            llr_location=llr_l,
            llr_total=llr_t + llr_a + llr_l,
        )

    def get_params_snapshot(self) -> dict[str, Any]:
        """Return full serializable priors, counts, and likelihood tables."""
        with self._lock:
            p_f, p_n = self._priors_unlocked()
            tables: dict[str, list[dict[str, Any]]] = {}
            for feat, bins_dict in self.counts.items():
                rows = []
                for b_val in FEATURE_CATEGORIES.get(feat, sorted(bins_dict.keys())):
                    c0 = bins_dict.get(b_val, {}).get(0, 0)
                    c1 = bins_dict.get(b_val, {}).get(1, 0)
                    pf = self._likelihood_unlocked(feat, b_val, 1)
                    pn = self._likelihood_unlocked(feat, b_val, 0)
                    post = self._single_feature_posterior(pf, pn, p_f, p_n)
                    rows.append(
                        {
                            "bin": b_val,
                            "normal_count": c0,
                            "fraud_count": c1,
                            "p_given_fraud": pf,
                            "p_given_normal": pn,
                            "p_fraud_given_bin": post,
                            "llr": math.log(pf) - math.log(pn),
                        }
                    )
                tables[feat] = rows

            return {
                "alpha": self.alpha,
                "class_totals": {
                    "normal": self.class_totals.get(0, 0),
                    "fraud": self.class_totals.get(1, 0),
                },
                "priors": {"fraud": p_f, "normal": p_n},
                "features": tables,
            }
