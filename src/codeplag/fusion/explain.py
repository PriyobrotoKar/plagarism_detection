"""Per-pair explanations: SHAP contributions grouped by signal, and the top drivers."""

from __future__ import annotations

from .features import GROUPS


def top_contributions(shap_values: dict[str, float], k: int = 5) -> list[tuple[str, float]]:
    return sorted(shap_values.items(), key=lambda kv: -abs(kv[1]))[:k]


def by_group(shap_values: dict[str, float]) -> dict[str, float]:
    return {g: sum(shap_values.get(f, 0.0) for f in fs) for g, fs in GROUPS.items()}
