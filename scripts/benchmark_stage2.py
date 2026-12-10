"""Reproducible robustness measurement for Stage 2 (structural) against Stage 1 (lexical).

Real programs (Python standard-library modules) are disguised at the source level with Python's `ast`
module: top-level functions reordered (T5) or dead statements inserted into every block (T6). Both the
original and the copy go through `ast.unparse`, so only the disguise differs; the "unparse only" row
shows the effect of reformatting alone (raw source vs ast.unparse).

    .venv/bin/python scripts/benchmark_stage2.py --modules 30
"""

from __future__ import annotations

import argparse
import ast
import platform
import random
import statistics
import time
from pathlib import Path

from codeplag.config import StructuralConfig
from codeplag.eval.synthetic import (
    insert_dead_code_source,
    reorder_functions_source,
    stdlib_sources,
)
from codeplag.lexical import compare_pair
from codeplag.preprocess import normalise
from codeplag.structural import build_profile, score_pair
from codeplag.types import Language, SourceFile, Submission


def _norm(sid: str, src: str):
    return normalise(Submission(sid, Language.PYTHON, [SourceFile(Path("a.py"), src)]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modules", type=int, default=30)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    cfg = StructuralConfig()
    rng = random.Random(args.seed)
    rows: dict[str, list[dict[str, float]]] = {}
    pairs = 0
    start = time.perf_counter()
    for name, raw_src in stdlib_sources(args.modules, seed=1):
        src = ast.unparse(ast.parse(raw_src))
        a = _norm(name, src)
        pa = build_profile(a, cfg)
        variants = [("unparse only", raw_src), ("reorder (T5)", reorder_functions_source(src, rng))]
        variants += [(f"dead code every {n}", insert_dead_code_source(src, n, rng)) for n in (4, 2, 1)]
        for label, variant in variants:
            b = _norm(name + "_v", variant)
            f, _ = score_pair(pa, build_profile(b, cfg), cfg)
            f["lex"] = compare_pair(a, b)["lex_jaccard_raw"]
            rows.setdefault(label, []).append(f)
            pairs += 1
    elapsed = time.perf_counter() - start

    print(f"Python {platform.python_version()}; {args.modules} modules, {pairs} pairs in {elapsed:.1f}s "
          f"(L_min={cfg.gst_min_match}, h_min={cfg.ast_min_height})\n")
    print(f"{'disguise':<22}{'lexical':>9}{'GST':>7}{'AST':>7}{'CF':>7}   (mean similarity)")
    for label, fs in rows.items():
        m = lambda key, fs=fs: statistics.mean(x[key] for x in fs)  # noqa: E731
        print(f"{label:<22}{m('lex'):>9.2f}{m('struct_gst'):>7.2f}{m('struct_ast_dice'):>7.2f}{m('struct_cf_similarity'):>7.2f}")


if __name__ == "__main__":
    main()
