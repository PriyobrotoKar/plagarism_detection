"""Reproducible benchmark for Stage 01 (preprocessing) and Stage 1 (lexical candidates).

Honest submissions are modules of the running Python's standard library; plagiarised ones are copies
disguised by dead-code insertion, function reordering or partial copying (codeplag.eval.synthetic).
Results depend on the Python version, because the standard library differs between versions.

    .venv/bin/python scripts/benchmark_stage1.py --plagiarised 40
"""

from __future__ import annotations

import argparse
import platform
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

from codeplag.config import LexicalConfig
from codeplag.eval.synthetic import build_cohort, stdlib_programs
from codeplag.lexical import generate_candidates
from codeplag.preprocess import preprocess_cohort
from codeplag.types import Language, SourceFile, Submission


def time_preprocessing(n: int) -> tuple[float, int, int]:
    import sysconfig

    lib = Path(sysconfig.get_paths()["stdlib"])
    progs = stdlib_programs(n, seed=0)
    subs = []
    for p in progs:
        path = lib / (p.submission.id.replace(".", "/") + ".py")
        subs.append(Submission(p.submission.id, Language.PYTHON, [SourceFile(path, path.read_text(errors="replace"))]))
    lines = sum(s.files[0].text.count("\n") for s in subs)
    t = time.perf_counter()
    cohort = preprocess_cohort(subs)
    elapsed = time.perf_counter() - t
    tokens = sum(len(s.tokens) for s in cohort.submissions)
    return elapsed, lines, tokens


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plagiarised", type=int, default=40)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    available = len(stdlib_programs(None))
    n_honest = available - args.plagiarised  # plagiarised copies need distinct host modules too
    print(f"Python {platform.python_version()} on {platform.machine()}; {available} usable stdlib modules\n")

    pre_s, lines, tokens = time_preprocessing(n_honest)
    print(f"Preprocessing: {n_honest} files, {lines:,} lines, {tokens:,} tokens in {pre_s:.2f}s")

    cohort, truth, kinds = build_cohort(n_honest - args.plagiarised, args.plagiarised, args.seed)
    cfg = LexicalConfig(candidate_top_k=0, candidate_top_k_per_submission=0)
    t = time.perf_counter()
    result = generate_candidates(cohort, cfg)
    lex_s = time.perf_counter() - t
    found = {(p.a, p.b): p.features for p in result.candidates}
    n = len(cohort.submissions)
    recall = len(truth & found.keys()) / len(truth)
    print(f"Lexical stage: {n} submissions, {result.n_pairs_total:,} pairs in {lex_s:.2f}s "
          f"(k={cfg.k}, w={cfg.w}, threshold {cfg.candidate_min_score})")
    print(f"  candidates: {len(result.candidates):,}   reduction ratio: {result.reduction_ratio:.3%}")
    print(f"  candidate recall on planted pairs: {recall:.1%} ({len(truth & found.keys())}/{len(truth)})\n")

    by_kind = defaultdict(list)
    for pair, kind in kinds.items():
        f = found.get(pair)
        by_kind[kind].append(max(f["lex_jaccard_idf"], f["lex_containment_ab"], f["lex_containment_ba"]) if f else 0.0)
    print(f"  {'disguise':<20}{'pairs':>6}{'mean score':>12}{'min score':>11}")
    for kind, scores in sorted(by_kind.items()):
        print(f"  {kind:<20}{len(scores):>6}{statistics.mean(scores):>12.2f}{min(scores):>11.2f}")


if __name__ == "__main__":
    sys.exit(main())
