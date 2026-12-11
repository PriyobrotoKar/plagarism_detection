"""Fusion models: the trained bundle (XGBoost + calibrator + threshold) and a heuristic fallback."""

from __future__ import annotations

import json
import pickle
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .features import FEATURES, SCHEMA_VERSION, feature_matrix

# Fallback: weighted average of the main similarity per stage (renormalised over available signals).
HEURISTIC_WEIGHTS = {"lex_jaccard_idf": 0.25, "struct_gst": 0.25, "struct_ast_dice": 0.2, "sem_sim": 0.3}


def score_average(rows: list[dict[str, float]], weights: dict[str, float] = HEURISTIC_WEIGHTS) -> np.ndarray:
    out = []
    for r in rows:
        avail = {k: w for k, w in weights.items() if not np.isnan(r.get(k, np.nan))}
        total = sum(avail.values())
        out.append(sum(r[k] * w for k, w in avail.items()) / total if total else 0.0)
    return np.array(out)


@dataclass
class HeuristicModel:
    """Used when no trained bundle exists. Scores are similarity averages, NOT calibrated probabilities."""

    threshold: float = 0.6
    calibrated: bool = False
    kind: str = "heuristic"

    def predict_proba(self, rows: list[dict[str, float]]) -> np.ndarray:
        return score_average(rows)

    def explain(self, rows: list[dict[str, float]]) -> list[dict[str, float]]:
        out = []
        for r in rows:
            avail = {k: w for k, w in HEURISTIC_WEIGHTS.items() if not np.isnan(r.get(k, np.nan))}
            total = sum(avail.values()) or 1.0
            out.append({k: r[k] * w / total for k, w in avail.items()})
        return out


@dataclass
class FusionBundle:
    classifier: Any
    calibrator: Any
    threshold: float
    feature_names: tuple[str, ...] = FEATURES
    schema_version: int = SCHEMA_VERSION
    meta: dict = field(default_factory=dict)
    calibrated: bool = True
    kind: str = "xgboost"
    _explainer: Any = None

    def raw_scores(self, rows: list[dict[str, float]]) -> np.ndarray:
        return self.classifier.predict_proba(feature_matrix(rows, self.feature_names))[:, 1]

    def predict_proba(self, rows: list[dict[str, float]]) -> np.ndarray:
        if not rows:
            return np.zeros(0)
        return self.calibrator(self.raw_scores(rows))

    def explain(self, rows: list[dict[str, float]]) -> list[dict[str, float]]:
        """SHAP contributions (log-odds of the uncalibrated classifier) per feature, per pair."""
        if not rows:
            return []
        if self._explainer is None:
            import shap

            self._explainer = shap.TreeExplainer(self.classifier)
        values = self._explainer.shap_values(feature_matrix(rows, self.feature_names))
        values = values[1] if isinstance(values, list) else values
        return [{f: float(v) for f, v in zip(self.feature_names, row)} for row in values]

    def save(self, directory: str | Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        explainer, self._explainer = self._explainer, None
        try:
            with (directory / "bundle.pkl").open("wb") as f:
                pickle.dump(self, f)
        finally:
            self._explainer = explainer
        (directory / "bundle.json").write_text(json.dumps(
            {"threshold": self.threshold, "feature_names": list(self.feature_names),
             "schema_version": self.schema_version, **self.meta}, indent=2, default=str))

    @staticmethod
    def load(directory: str | Path) -> FusionBundle:
        with (Path(directory) / "bundle.pkl").open("rb") as f:
            bundle = pickle.load(f)
        if bundle.schema_version != SCHEMA_VERSION:
            raise ValueError(f"fusion bundle schema {bundle.schema_version}, code expects {SCHEMA_VERSION}")
        return bundle


def load_model(directory: str | Path | None) -> FusionBundle | HeuristicModel:
    """The trained bundle if one exists (and matches the feature schema), else the heuristic fallback."""
    if directory is not None and (Path(directory) / "bundle.pkl").exists():
        return FusionBundle.load(directory)
    return HeuristicModel()
