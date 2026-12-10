"""Measure how often obfuscated variants keep the original's behaviour (Stage 03 acceptance).

For every seed program, `--per-seed` variants of 1-5 random transforms are generated and verified by
differential testing. Reports the overall pass rate, the pass rate per language, and, for failures,
which transforms were involved.

    .venv/bin/python scripts/measure_obfuscation.py --per-seed 20
"""

from __future__ import annotations

import argparse
import collections
import random
import sys
import time
from pathlib import Path

from codeplag.obfuscate import Outcome, obfuscate, verify
from codeplag.types import EXTENSIONS

SEEDS = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "seeds"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--per-seed", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--seeds-dir", type=Path, default=SEEDS)
    ap.add_argument("--show-failures", action="store_true")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    by_lang = collections.defaultdict(collections.Counter)
    used, failed_with = collections.Counter(), collections.Counter()
    lengths = collections.Counter()
    start = time.perf_counter()
    for path in sorted(args.seeds_dir.rglob("*.*")):
        lang = EXTENSIONS.get(path.suffix)
        if lang is None:
            continue
        source = path.read_text()
        for _ in range(args.per_seed):
            variant = obfuscate(source, lang, rng)
            lengths[len(variant.transforms)] += 1
            result = verify(source, variant.source, lang, rng=rng)
            by_lang[lang.value][result.outcome.value] += 1
            used.update(variant.transforms)
            if result.outcome is Outcome.FAILED:
                failed_with.update(variant.transforms)
                if args.show_failures:
                    print(f"--- {path.name} {variant.transforms}: {result.reason}\n" + "\n".join(d[:800] for d in result.details))
    total = collections.Counter()
    for c in by_lang.values():
        total.update(c)
    n = sum(total.values())
    print(f"{n} variants in {time.perf_counter() - start:.0f}s; transforms per variant: "
          + ", ".join(f"{k}: {v}" for k, v in sorted(lengths.items())))
    for lang, c in sorted(by_lang.items()):
        m = sum(c.values())
        print(f"  {lang:<7} verified {c['verified']}/{m} ({c['verified'] / m:.1%})  failed {c['failed']}  unverifiable {c['unverifiable']}")
    print(f"  overall verified {total['verified']}/{n} ({total['verified'] / n:.1%})")
    print("  transform use (in failed variants): " + ", ".join(
        f"{t} {used[t]} ({failed_with[t]})" for t in sorted(used, key=lambda t: int(t[1:]))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
