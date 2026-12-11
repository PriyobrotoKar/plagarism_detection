"""Features for labelled dataset pairs (training / evaluating the fusion model).

Pairs are grouped into cohorts by (split, dataset), like one large assignment each: lexical IDF and
structural template statistics come from that cohort. `cohort_sem_mean` is computed per problem
(an assignment is one problem). Pairs touching a trivial program (< min_tokens) are skipped, as the
pipeline would skip them.
"""

from __future__ import annotations

import time
from collections import defaultdict
from pathlib import Path

from codeplag.config import LexicalConfig, SemanticConfig, StructuralConfig
from codeplag.data import Pair, Program
from codeplag.lexical.candidates import fingerprint_cohort
from codeplag.lexical.index import FingerprintIndex
from codeplag.lexical.similarity import lexical_features
from codeplag.preprocess import Cohort, preprocess_cohort
from codeplag.structural import score as structural
from codeplag.types import Language, PairScore, SourceFile, Submission

from .features import add_context_features, cohort_sem_mean

_EXT = {"c": ".c", "cpp": ".cpp", "java": ".java", "python": ".py"}


def to_submission(p: Program) -> Submission:
    return Submission(p.id, Language(p.language), [SourceFile(Path("main" + _EXT[p.language]), p.source)])


def cohort_pair_features(cohort: Cohort, pairs: list[PairScore], encoder=None, cache=None,
                         problem_of: dict[str, str] | None = None, lex: LexicalConfig | None = None,
                         struct: StructuralConfig | None = None, sem: SemanticConfig | None = None) -> None:
    """Fill every pair's features (lexical with cohort IDF, structural, semantic, size, cohort) in place."""
    lex, struct = lex or LexicalConfig(), struct or StructuralConfig()
    fps = fingerprint_cohort(cohort, lex)
    index = FingerprintIndex.build({k: v.hashes for k, v in fps.items()}, lex.min_docs_for_idf)
    profiles = structural.build_profiles(cohort, struct)
    for p in pairs:
        p.features.update(lexical_features(fps[p.a].hashes, fps[p.b].hashes, index.idf))
        p.features.update(structural.score_pair(profiles[p.a], profiles[p.b], struct)[0])
    subs = {s.submission.id: s for s in cohort.comparable}
    sem_by_problem: dict[str, float] = {}
    if encoder is not None:
        from codeplag.semantic.similarity import build_profiles, score_pair

        sprofiles = build_profiles(cohort, encoder, sem or SemanticConfig(), cache)
        for p in pairs:
            p.features.update(score_pair(sprofiles[p.a], sprofiles[p.b], top_k=0)[0])
        groups: defaultdict[str, dict] = defaultdict(dict)
        for sid, prof in sprofiles.items():
            groups[(problem_of or {}).get(sid, "")][sid] = prof
        sem_by_problem = {k: cohort_sem_mean(v) for k, v in groups.items()}
    add_context_features(subs, pairs)
    if sem_by_problem:
        for p in pairs:
            vals = [sem_by_problem.get((problem_of or {}).get(x, ""), float("nan")) for x in (p.a, p.b)]
            p.features["cohort_sem_mean"] = float(sum(vals) / len(vals))


def dataset_features(programs: dict[str, Program], pairs: list[Pair], encoder=None, cache=None,
                     log=print) -> list[dict]:
    """One row per usable pair: identifying fields plus every feature."""
    groups: dict[tuple[str, str], list[Pair]] = defaultdict(list)
    for p in pairs:
        groups[(p.split, programs[p.a].dataset)].append(p)
    rows = []
    for (split, dataset), group in sorted(groups.items()):
        start = time.perf_counter()
        ids = sorted({x for p in group for x in (p.a, p.b)})
        cohort = preprocess_cohort([to_submission(programs[i]) for i in ids])
        comparable = {s.submission.id for s in cohort.comparable}
        usable = [p for p in group if p.a in comparable and p.b in comparable]
        scores = [PairScore(p.a, p.b) for p in usable]
        cohort_pair_features(cohort, scores, encoder, cache, {i: programs[i].problem_id for i in ids})
        for pair, score in zip(usable, scores):
            rows.append({"a": pair.a, "b": pair.b, "label": pair.label, "kind": pair.kind, "split": pair.split,
                         "dataset": dataset, "level": pair.level, "transforms": pair.transforms,
                         "language": programs[pair.a].language, **score.features})
        log(f"  {split}/{dataset}: {len(ids)} programs, {len(usable)}/{len(group)} pairs "
            f"({len(group) - len(usable)} with a trivial program), {time.perf_counter() - start:.0f}s")
    return rows
