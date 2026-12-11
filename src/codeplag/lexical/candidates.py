"""Intra-cohort candidate generation (report §MinHash LSH, last paragraph).

For cohorts up to a few hundred submissions the exact IDF-weighted overlap of *every* pair is computed
through the inverted index: only pairs that share at least one informative fingerprint are touched, so
the cost is proportional to the number of shared fingerprints, not to n^2 * m.

A pair becomes a candidate for the expensive stages if
  * max(S_lex, C(a->b), C(b->a)) >= ``candidate_min_score``, or
  * it is among the ``max(candidate_top_k, candidate_top_k_per_submission * n)`` highest-scoring pairs
    (a floor that grows with the cohort, so large classes are not starved of candidates).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations

from codeplag.config import LexicalConfig
from codeplag.preprocess import Cohort
from codeplag.types import NormalisedSubmission, PairScore

from .index import FingerprintIndex
from .similarity import candidate_score, lexical_features
from .winnow import Fingerprints, fingerprint


@dataclass
class LexicalResult:
    fingerprints: dict[str, Fingerprints]
    index: FingerprintIndex
    candidates: list[PairScore]
    pairs_with_overlap: int = 0
    stats: dict[str, float] = field(default_factory=dict)

    @property
    def n_pairs_total(self) -> int:
        n = self.index.n
        return n * (n - 1) // 2

    @property
    def reduction_ratio(self) -> float:
        """Fraction of all pairs discarded by Stage 1."""
        total = self.n_pairs_total
        return 1.0 - len(self.candidates) / total if total else 0.0


def fingerprint_submission(norm: NormalisedSubmission, config: LexicalConfig) -> Fingerprints:
    return fingerprint(norm.kinds, config.k, config.w)


def fingerprint_cohort(cohort: Cohort, config: LexicalConfig) -> dict[str, Fingerprints]:
    """Fingerprints of every comparable submission, with template fingerprints removed."""
    fps = {s.submission.id: fingerprint_submission(s, config) for s in cohort.comparable}
    if cohort.template is not None:
        template_hashes = fingerprint_submission(cohort.template, config).hashes
        for fp in fps.values():
            fp.discard(template_hashes)
    return fps


def _accumulate_overlap(index: FingerprintIndex) -> dict[tuple[str, str], float]:
    """Shared IDF mass for every pair sharing at least one fingerprint with non-zero weight."""
    shared: dict[tuple[str, str], float] = defaultdict(float)
    for h, docs in index.postings.items():
        if len(docs) < 2:
            continue
        weight = index.idf(h, len(docs))
        if weight <= 0:
            continue
        for a, b in combinations(sorted(docs), 2):
            shared[(a, b)] += weight
    return shared


def generate_candidates(cohort: Cohort, config: LexicalConfig | None = None) -> LexicalResult:
    config = config or LexicalConfig()
    fps = fingerprint_cohort(cohort, config)
    index = FingerprintIndex.build({sid: fp.hashes for sid, fp in fps.items()}, config.min_docs_for_idf)
    totals = {sid: index.weight(sid) for sid in index.docs}

    scored: list[tuple[float, str, str]] = []
    for (a, b), inter in _accumulate_overlap(index).items():
        s_lex = inter / (totals[a] + totals[b] - inter) if totals[a] + totals[b] - inter > 0 else 0.0
        c_ab = inter / totals[a] if totals[a] else 0.0
        c_ba = inter / totals[b] if totals[b] else 0.0
        scored.append((max(s_lex, c_ab, c_ba), a, b))
    scored.sort(key=lambda t: (-t[0], t[1], t[2]))

    top_k = max(config.candidate_top_k, config.candidate_top_k_per_submission * index.n)
    selected = [
        (a, b)
        for rank, (score, a, b) in enumerate(scored)
        if score >= config.candidate_min_score or rank < top_k
    ]
    candidates = []
    for a, b in selected:
        feats = lexical_features(index.docs[a], index.docs[b], index.idf)
        candidates.append(PairScore(a=a, b=b, features=feats))
    candidates.sort(key=lambda p: -candidate_score(p.features))

    result = LexicalResult(fps, index, candidates, pairs_with_overlap=len(scored))
    result.stats = {
        "n_submissions": index.n,
        "n_pairs_total": result.n_pairs_total,
        "n_candidates": len(candidates),
        "reduction_ratio": result.reduction_ratio,
    }
    return result


def compare_pair(a: NormalisedSubmission, b: NormalisedSubmission, config: LexicalConfig | None = None) -> dict[str, float]:
    """Lexical features for a single pair outside a cohort (uniform weights: no cohort statistics)."""
    config = config or LexicalConfig()
    fa = fingerprint_submission(a, config).hashes
    fb = fingerprint_submission(b, config).hashes
    return lexical_features(fa, fb, lambda h: 1.0)
