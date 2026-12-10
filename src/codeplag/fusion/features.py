"""Feature assembly for the fusion classifier (report Table "Feature vector").

Classifier inputs (FEATURES, fixed order, versioned by SCHEMA_VERSION):
  lexical     lex_jaccard_idf, lex_containment_ab/ba, lex_jaccard_raw
  structural  struct_gst, struct_gst_longest_tile, struct_gst_tiles, struct_ast_dice, struct_cf_similarity
  semantic    sem_sim, sem_max, sem_min_best
  size        size_log_tokens_min/max, size_ratio, template_fraction_max
  language    lang_c, lang_cpp, lang_java, lang_python
  cohort      cohort_sem_mean (mean pairwise similarity of the whole assignment: a high value means the
              problem itself forces similar solutions)

A missing signal (e.g. semantic stage switched off) is NaN; the classifier is trained with such rows.
Within-cohort percentile ranks are computed for reports (`pct_*`) but are not classifier inputs: the
labelled training pairs are distributed nothing like the candidate pairs of a real cohort.
"""

from __future__ import annotations

import math

import numpy as np

from codeplag.lexical.similarity import FEATURES as LEXICAL
from codeplag.semantic.similarity import FEATURES as SEMANTIC
from codeplag.structural.score import FEATURES as STRUCTURAL
from codeplag.types import Language, NormalisedSubmission, PairScore

SCHEMA_VERSION = 1
SIZE = ("size_log_tokens_min", "size_log_tokens_max", "size_ratio", "template_fraction_max")
LANGS = tuple(f"lang_{l.value}" for l in Language)
COHORT = ("cohort_sem_mean",)
FEATURES: tuple[str, ...] = (*LEXICAL, *STRUCTURAL, *SEMANTIC, *SIZE, *LANGS, *COHORT)
GROUPS = {"lexical": LEXICAL, "structural": STRUCTURAL, "semantic": (*SEMANTIC, "cohort_sem_mean"),
          "size": SIZE, "language": LANGS}
PERCENTILE_OF = ("lex_jaccard_idf", "struct_gst", "struct_ast_dice", "sem_sim")


def size_features(a: NormalisedSubmission, b: NormalisedSubmission) -> dict[str, float]:
    na, nb = len(a.tokens), len(b.tokens)
    lang = a.submission.language.value
    out = {
        "size_log_tokens_min": math.log1p(min(na, nb)),
        "size_log_tokens_max": math.log1p(max(na, nb)),
        "size_ratio": min(na, nb) / max(na, nb) if max(na, nb) else 0.0,
        "template_fraction_max": max(a.template_fraction_removed, b.template_fraction_removed),
    }
    out.update({f: float(f == f"lang_{lang}") for f in LANGS})
    return out


def cohort_sem_mean(profiles) -> float:
    """Mean pairwise cosine of submission-level vectors (mean of chunk embeddings, re-normalised)."""
    vecs = []
    for prof in profiles.values():
        if len(prof.embeddings):
            v = prof.embeddings.mean(axis=0)
            vecs.append(v / (np.linalg.norm(v) or 1.0))
    n = len(vecs)
    if n < 2:
        return float("nan")
    s = np.sum(vecs, axis=0)
    return float((s @ s - n) / (n * (n - 1)))


def add_context_features(subs: dict[str, NormalisedSubmission], pairs: list[PairScore],
                         cohort_sem: float = float("nan")) -> None:
    for p in pairs:
        p.features.update(size_features(subs[p.a], subs[p.b]))
        p.features["cohort_sem_mean"] = cohort_sem


def add_percentiles(pairs: list[PairScore], keys=PERCENTILE_OF) -> None:
    """pct_<key>: fraction of pairs in this run scoring at most this pair (for reports only)."""
    for key in keys:
        vals = np.array([p.features.get(key, np.nan) for p in pairs], dtype=float)
        ok = ~np.isnan(vals)
        if not ok.any():
            continue
        sorted_vals = np.sort(vals[ok])
        for p, v in zip(pairs, vals):
            if not np.isnan(v):
                p.features[f"pct_{key}"] = float(np.searchsorted(sorted_vals, v, side="right") / len(sorted_vals))


def feature_matrix(rows: list[dict[str, float]], names=FEATURES) -> np.ndarray:
    return np.array([[r.get(f, np.nan) for f in names] for r in rows], dtype=np.float32)
