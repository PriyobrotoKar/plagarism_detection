"""Probability calibration (isotonic regression; Platt scaling as an alternative) and its diagnostics."""

from __future__ import annotations

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression


class Calibrator:
    def __init__(self, method: str = "isotonic") -> None:
        self.method = method
        self.model = None

    def fit(self, scores: np.ndarray, labels: np.ndarray) -> Calibrator:
        if self.method == "isotonic":
            self.model = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(scores, labels)
        elif self.method == "platt":
            self.model = LogisticRegression().fit(scores.reshape(-1, 1), labels)
        else:
            raise ValueError(self.method)
        return self

    def __call__(self, scores: np.ndarray) -> np.ndarray:
        if self.model is None:
            return scores
        if self.method == "isotonic":
            return self.model.predict(scores)
        return self.model.predict_proba(scores.reshape(-1, 1))[:, 1]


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
