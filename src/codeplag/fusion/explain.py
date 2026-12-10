"""Per-pair explanations: SHAP contributions grouped by signal, and the top drivers."""

from __future__ import annotations

from .features import GROUPS

# Context features (language, cohort mean) shift the score but are not evidence about the pair itself;
# reviewers are shown the evidence features only (the full SHAP vector stays in results.json).
CONTEXT = (*GROUPS["language"], "cohort_sem_mean")


def top_contributions(shap_values: dict[str, float], k: int = 5) -> list[tuple[str, float]]:
    evidence = {f: v for f, v in shap_values.items() if f not in CONTEXT}
    return sorted(evidence.items(), key=lambda kv: -abs(kv[1]))[:k]


def by_group(shap_values: dict[str, float]) -> dict[str, float]:
    return {g: sum(shap_values.get(f, 0.0) for f in fs) for g, fs in GROUPS.items()}
