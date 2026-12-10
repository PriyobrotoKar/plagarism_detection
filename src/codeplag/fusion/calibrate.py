"""Probability calibration (Platt scaling on the classifier's log-odds; isotonic regression as an
alternative) and its diagnostics.

Platt is the default: on a nearly separable calibration set isotonic regression collapses most scores to
exactly 0 or 1, which destroys the ranking (ties) and shows reviewers "probability 1.000"."""

from __future__ import annotations

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression


class Calibrator:
    def __init__(self, method: str = "platt") -> None:
        self.method = method
        self.model = None

    def fit(self, scores: np.ndarray, labels: np.ndarray) -> Calibrator:
        if self.method == "isotonic":
            self.model = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(scores, labels)
        elif self.method == "platt":
            try:  # scikit-learn >= 1.10 names the (inverse) regularisation strength `alpha`
                lr = LogisticRegression(alpha=1e-6)
            except TypeError:
                lr = LogisticRegression(C=1e6)
            self.model = lr.fit(_logit(scores), labels)
        else:
            raise ValueError(self.method)
        return self

    def __call__(self, scores: np.ndarray) -> np.ndarray:
        if self.model is None:
            return scores
        if self.method == "isotonic":
            return self.model.predict(scores)
        return self.model.predict_proba(_logit(scores))[:, 1]


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


def reliability(probs: np.ndarray, labels: np.ndarray, bins: int = 10) -> list[dict]:
    """Per equal-width bin: count, mean predicted probability, observed positive rate."""
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(probs, edges[1:-1]), 0, bins - 1)
    out = []
    for b in range(bins):
        m = idx == b
        if m.any():
            out.append({"bin": b, "lo": float(edges[b]), "hi": float(edges[b + 1]), "count": int(m.sum()),
                        "mean_prob": float(probs[m].mean()), "positive_rate": float(labels[m].mean())})
    return out


def ece(probs: np.ndarray, labels: np.ndarray, bins: int = 10) -> float:
    """Expected calibration error: bin-size-weighted |mean predicted - observed| over equal-width bins."""
    rows = reliability(probs, labels, bins)
    n = len(probs)
    return float(sum(r["count"] / n * abs(r["mean_prob"] - r["positive_rate"]) for r in rows)) if n else float("nan")
