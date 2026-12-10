"""Compute fusion features for every labelled pair (Stage 06 input).

    .venv/bin/python scripts/build_features.py --encoder models/unixcoder-codeplag
    .venv/bin/python scripts/build_features.py --no-semantic          # lexical + structural only

Writes data/processed/features.jsonl (one row per pair) and caches embeddings in
data/processed/embeddings_<model>.npz.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from codeplag.data import Pair, Program, load_jsonl
from codeplag.fusion.dataset import dataset_features

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    ap.add_argument("--encoder", default=str(ROOT / "models" / "unixcoder-codeplag"))
    ap.add_argument("--no-semantic", action="store_true")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    programs = {p.id: p for p in load_jsonl(args.data / "programs.jsonl", Program)}
    pairs = load_jsonl(args.data / "pairs.jsonl", Pair)
    encoder = cache = None
    if not args.no_semantic:
        from codeplag.semantic import EmbeddingCache, Encoder

        encoder = Encoder(args.encoder, batch_size=32)
        cache = EmbeddingCache(args.data / f"embeddings_{re.sub(r'[^A-Za-z0-9]+', '_', Path(args.encoder).name)}.npz")
        print(f"encoder {args.encoder} on {encoder.device}", flush=True)
    start = time.perf_counter()
    rows = dataset_features(programs, pairs, encoder, cache, log=lambda m: print(m, flush=True))
    if cache is not None:
        cache.save()
    out = args.out or args.data / ("features_nosem.jsonl" if args.no_semantic else "features.jsonl")
    with out.open("w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"{len(rows)} rows -> {out} in {time.perf_counter() - start:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
