"""Lexical similarity measures between two fingerprint sets (report Eq. S_lex and C(a->b)).

    S_lex(a, b) = sum_{f in A∩B} idf(f) / sum_{f in A∪B} idf(f)      (IDF-weighted Jaccard)
    C(a -> b)   = sum_{f in A∩B} idf(f) / sum_{f in A} idf(f)         (how much of a is contained in b)
"""

from __future__ import annotations

from collections.abc import Callable

FEATURES = ("lex_jaccard_idf", "lex_containment_ab", "lex_containment_ba", "lex_jaccard_raw")


def _ratio(num: float, den: float) -> float:
    return num / den if den > 0 else 0.0


def lexical_features(a: set[int], b: set[int], idf: Callable[[int], float]) -> dict[str, float]:
    inter = a & b
    w_inter = sum(idf(h) for h in inter)
    w_a = sum(idf(h) for h in a)
    w_b = sum(idf(h) for h in b)
    return {
        "lex_jaccard_idf": _ratio(w_inter, w_a + w_b - w_inter),
        "lex_containment_ab": _ratio(w_inter, w_a),
        "lex_containment_ba": _ratio(w_inter, w_b),
        "lex_jaccard_raw": _ratio(len(inter), len(a | b)),
    }


def candidate_score(features: dict[str, float]) -> float:
    """Ranking score for the shortlist: max(S_lex, C(a->b), C(b->a))."""
    return max(features["lex_jaccard_idf"], features["lex_containment_ab"], features["lex_containment_ba"])
