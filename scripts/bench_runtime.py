"""Exp 5: run time and Stage-1 effectiveness vs cohort size, on real Python programs (2-20 KB files from
the standard library and installed packages) with planted disguised copies (20% of the cohort).

    .venv/bin/python scripts/bench_runtime.py --sizes 50 100 200 400
    .venv/bin/python scripts/bench_runtime.py --sizes 50 100 --semantic      # adds encoder time

Writes experiments/results/exp5_runtime.csv: per stage seconds, candidate pairs, reduction ratio,
candidate recall (share of planted pairs that reach the later stages) and final recall of planted pairs.
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
import time
from pathlib import Path

from codeplag.config import Config
from codeplag.eval import metrics as M
from codeplag.eval.synthetic import (
    insert_dead_code_source,
    reorder_functions_source,
)
from codeplag.obfuscate import obfuscate
from codeplag.pipeline import Pipeline, default_encoder_path
from codeplag.types import Language, SourceFile, Submission

ROOT = Path(__file__).resolve().parent.parent
DISGUISES = ["identical", "reorder", "rename+reformat", "dead code+rename", "partial 50%"]


def python_sources(n: int, seed: int) -> list[str]:
    """n distinct real Python files of student-program size (2-20 KB) from the standard library and the
    installed packages, chosen deterministically. Near-duplicate files (same text) are skipped."""
    import ast
    import sysconfig

    roots = [Path(sysconfig.get_paths()["stdlib"]), Path(sysconfig.get_paths()["purelib"])]
    files = sorted({f for r in roots for f in r.rglob("*.py") if "test" not in f.as_posix().lower()
                    and 2_000 <= f.stat().st_size <= 20_000})
    random.Random(seed).shuffle(files)
    out, seen = [], set()
    for f in files:
        try:
            text = f.read_text()
            ast.parse(text)
        except (UnicodeDecodeError, SyntaxError, ValueError):
            continue
        if text in seen:
            continue
        seen.add(text)
        out.append(text)
        if len(out) == n:
            return out
    raise RuntimeError(f"only {len(out)} usable Python files")


def cohort(n: int, seed: int) -> tuple[list[Submission], set[frozenset]]:
    """n submissions: 80% honest, 20% disguised copies of distinct honest ones."""
    rng = random.Random(seed)
    n_copies = max(1, n // 5)
    srcs = python_sources(n, seed)
    honest, hosts = srcs[: n - n_copies], srcs[n - n_copies:]
    subs = [(f"s{i:04d}", s) for i, s in enumerate(honest)]
    truth = set()
    for j, (src_i, host) in enumerate(zip(rng.sample(range(len(honest)), n_copies), hosts)):
        base = honest[src_i]
        kind = DISGUISES[j % len(DISGUISES)]
        if kind == "reorder":
            text = reorder_functions_source(base, rng)
        elif kind == "rename+reformat":
            text = obfuscate(base, "python", random.Random(rng.random()), allowed=["T1", "T2"]).source
        elif kind == "dead code+rename":
            text = insert_dead_code_source(obfuscate(base, "python", random.Random(rng.random()), allowed=["T2"]).source, 4, rng)
        elif kind == "partial 50%":
            lines = base.splitlines()
            text = host + "\n\n" + "\n".join(lines[: len(lines) // 2])
        else:
            text = base
        sid = f"c{j:04d}"
        subs.append((sid, text))
        truth.add(frozenset((f"s{src_i:04d}", sid)))
    out = [Submission(id=sid, language=Language.PYTHON, files=[SourceFile(path=Path("main.py"), text=t)]) for sid, t in subs]
    return out, truth


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sizes", type=int, nargs="+", default=[50, 100, 200, 400])
    ap.add_argument("--semantic", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--fusion", type=Path, default=ROOT / "models" / "fusion")
    ap.add_argument("--device", default="auto", help="encoder device: auto | cpu | mps | cuda")
    ap.add_argument("--threads", type=int, default=None, help="torch CPU threads (e.g. 4 for a 4-core laptop)")
    ap.add_argument("--out", type=Path, default=ROOT / "experiments" / "results" / "exp5_runtime.csv")
    args = ap.parse_args()
    config = Config()
    config.semantic.device = args.device
    if args.threads:
        import torch

        torch.set_num_threads(args.threads)
    pipe = Pipeline(config=config, semantic=args.semantic, encoder_path=default_encoder_path() if args.semantic else None,
                    fusion_dir=args.fusion, log=lambda m: None)
    rows = []
    for n in args.sizes:
        subs, truth = cohort(n, args.seed)
        start = time.perf_counter()
        result = pipe.run(subs)
        total = time.perf_counter() - start
        cands = {frozenset((p.a, p.b)) for p in result.candidates}
        flagged = {frozenset((p.a, p.b)) for p in result.report.pairs if p.flagged}
        row = {"submissions": len(subs), "semantic": args.semantic, "device": args.device if args.semantic else "", "total_seconds": total,
               **{f"{k}_seconds": v for k, v in result.timings.items()},
               "all_pairs": len(subs) * (len(subs) - 1) // 2, "candidate_pairs": len(cands),
               "reduction_ratio": M.reduction_ratio(len(subs), len(cands)),
               "candidate_recall": M.candidate_recall(cands, truth), "planted_pairs": len(truth),
               "planted_flagged_recall": M.candidate_recall(flagged, truth),
               "other_flagged_pairs": len(flagged - truth), "model": result.report.model}
        rows.append(row)
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    exists = args.out.exists()
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with args.out.open("a" if exists else "w", newline="") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore", lineterminator="\n")
        if not exists:
            w.writeheader()
        w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
