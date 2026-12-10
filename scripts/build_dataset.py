"""Build the training/validation/test pairs from whatever datasets are present (Stage 03).

Steps: load datasets -> split by problem (70:15:15) -> obfuscate originals (1-5 random transforms,
each variant verified by differential testing; failures discarded) -> build positive, hard-negative and
easy-negative pairs inside each split -> write data/processed/{programs,pairs}.jsonl and a summary.

    .venv/bin/python scripts/build_dataset.py --variants 2 --max-per-problem 20
    .venv/bin/python scripts/build_dataset.py --seeds-only        # tiny dataset from the test seeds

BigCloneBench keeps its official CodeXGLUE splits (its functions have no problem ids).
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import random
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from codeplag.data import (
    Program,
    build_pairs,
    load_bigclonebench,
    load_irplag,
    load_jsonl,
    load_poj104,
    save_jsonl,
    split_problems_by_dataset,
)
from codeplag.data.loaders import POJ104_PRELUDE
from codeplag.obfuscate import Outcome, obfuscate, verify
from codeplag.types import EXTENSIONS, Language

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"


def seed_programs() -> list[Program]:
    out = []
    for path in sorted((ROOT / "tests" / "fixtures" / "seeds").rglob("*.*")):
        lang = EXTENSIONS[path.suffix]
        out.append(Program(f"seed/{lang.value}/{path.stem.lower()}", f"seed/{path.stem.lower()}", lang.value,
                           path.read_text(), "seeds", author=lang.value))
    return out


def _make_variant(task: tuple[Program, int, int, bool]) -> tuple[str, Program | None]:
    """One variant of one original; its own seeded RNG, so results do not depend on scheduling."""
    prog, k, seed, verify_on = task
    rng = random.Random(f"{seed}:{prog.id}:{k}")
    lang = Language(prog.language)
    v = obfuscate(prog.source, lang, rng)
    if not v.transforms:
        return "no_transform", None
    outcome = "not_checked"
    if verify_on:
        prelude = POJ104_PRELUDE[prog.language] if prog.dataset == "poj104" else ""
        outcome = verify(prog.source, v.source, lang, rng=rng, prelude=prelude).outcome.value
        if outcome == Outcome.FAILED.value:
            return outcome, None
    return outcome, Program(f"{prog.id}~v{k}", prog.problem_id, prog.language, v.source, prog.dataset,
                            family_id=prog.id, transforms=v.transforms, meta={"verification": outcome})


def obfuscate_programs(originals: list[Program], per_program: int, seed: int, verify_on: bool,
                       stats: collections.Counter, workers: int) -> list[Program]:
    tasks = [(prog, k, seed, verify_on) for prog in originals for k in range(per_program)]
    variants = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, (outcome, variant) in enumerate(pool.map(_make_variant, tasks, chunksize=4), 1):
            stats[outcome] += 1
            if variant is not None:
                variants.append(variant)
            if i % 200 == 0:
                print(f"  {i}/{len(tasks)} variants: {dict(stats)}", flush=True)
    return variants


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--variants", type=int, default=2, help="obfuscated variants per original")
    ap.add_argument("--max-per-problem", type=int, default=20, help="cap on originals per problem (POJ-104 has 500)")
    ap.add_argument("--no-verify", action="store_true", help="skip behaviour verification (fast, less safe)")
    ap.add_argument("--seeds-only", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--reuse", action="store_true",
                    help="reuse programs and variants from <out>/programs.jsonl; rebuild only splits and pairs")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    start = time.perf_counter()

    programs: list[Program] = []
    annotated = []
    if args.reuse:
        programs = load_jsonl(args.out / "programs.jsonl", Program)
        if any(p.dataset == "irplag" for p in programs):
            annotated = load_irplag(next((RAW / "irplag").glob("*.zip"), RAW / "irplag"))[1]
        print(f"reusing {len(programs)} programs from {args.out / 'programs.jsonl'}")
    elif args.seeds_only:
        programs += seed_programs()
    else:
        if (RAW / "irplag").exists():
            p, a = load_irplag(next((RAW / "irplag").glob("*.zip"), RAW / "irplag"))
            programs += p
            annotated += a
            print(f"IR-Plag: {len(p)} programs, {len(a)} annotated plagiarised pairs")
        if (RAW / "poj104").exists():
            p = load_poj104(next((RAW / "poj104").glob("*.tar.gz"), RAW / "poj104"))
            by_problem = collections.defaultdict(list)
            for prog in p:
                by_problem[prog.problem_id].append(prog)
            p = [x for ps in by_problem.values() for x in rng.sample(ps, min(len(ps), args.max_per_problem))]
            programs += p
            print(f"POJ-104: {len(p)} programs (<= {args.max_per_problem} per problem)")
        if not programs:
            print("no datasets in data/raw; run scripts/download_datasets.py or use --seeds-only")
            return 1

    split_of = split_problems_by_dataset(((p.dataset, p.problem_id) for p in programs), seed=args.seed)
    stats: collections.Counter = collections.Counter()
    if args.reuse:  # variants already made; failed ones were never saved
        stats.update(p.meta.get("verification", "unknown") for p in programs if p.transforms)
    else:
        originals = [p for p in programs if p.family_id == p.id]
        programs += obfuscate_programs(originals, args.variants, args.seed, not args.no_verify, stats, args.workers)
    pairs = build_pairs(programs, split_of, rng, annotated=annotated)

    bcb_pairs = []
    if not args.seeds_only and not args.reuse and (RAW / "bigclonebench").exists():
        bcb_programs, bcb_pairs = load_bigclonebench(RAW / "bigclonebench")
        save_jsonl(bcb_programs, args.out / "bigclonebench_programs.jsonl")
        save_jsonl(bcb_pairs, args.out / "bigclonebench_pairs.jsonl")

    save_jsonl(programs, args.out / "programs.jsonl")
    save_jsonl(pairs, args.out / "pairs.jsonl")
    summary = {
        "programs": len(programs),
        "variants": stats,
        "pairs": collections.Counter(f"{p.split}/{p.kind}" for p in pairs),
        "problems_per_split": collections.Counter(split_of.values()),
        "problems_per_split_by_dataset": collections.Counter(
            f"{p.dataset}/{split_of[p.problem_id]}" for p in {p.problem_id: p for p in programs}.values()),
        "bigclonebench_pairs": len(bcb_pairs) if not args.reuse else "unchanged (--reuse)",
        "seconds": round(time.perf_counter() - start, 1),
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
