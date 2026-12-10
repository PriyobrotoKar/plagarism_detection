"""Fine-tune the semantic encoder contrastively on the Stage 03 pairs (report §Stage 3).

    .venv/bin/python scripts/train_encoder.py                    # train, keep best epoch by val ROC-AUC
    .venv/bin/python scripts/train_encoder.py --eval-only --model models/unixcoder-codeplag --split test

Reads data/processed/{programs,pairs}.jsonl; writes models/unixcoder-codeplag/ (weights, tokenizer,
training.json, README.md) and a JSON-lines log. Validation and test scores are `sem_sim` over function
chunks, i.e. exactly the feature the pipeline uses.
"""

from __future__ import annotations

import argparse
import collections
import json
import random
import sys
import time
from pathlib import Path

from codeplag.data import Pair, Program, load_jsonl
from codeplag.semantic import DEFAULT_MODEL, Encoder
from codeplag.semantic.train import (
    TrainConfig,
    chunk_scorer,
    evaluate,
    mine_examples,
    train,
    write_model_card,
)

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "data" / "processed")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--out", type=Path, default=ROOT / "models" / "unixcoder-codeplag")
    ap.add_argument("--eval-only", action="store_true")
    ap.add_argument("--split", default="val", choices=["val", "test"])
    ap.add_argument("--device", default="auto")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch-pairs", type=int, default=16)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--temperature", type=float, default=0.05)
    ap.add_argument("--max-tokens", type=int, default=256, help="truncation during training (memory)")
    ap.add_argument("--max-steps-per-epoch", type=int, default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--freeze-layers", type=int, default=6, help="lower transformer layers kept fixed")
    args = ap.parse_args()

    programs = {p.id: p for p in load_jsonl(args.data / "programs.jsonl", Program)}
    pairs = load_jsonl(args.data / "pairs.jsonl", Pair)
    encoder = Encoder(args.model, device=args.device, batch_size=32)
    print(f"model {args.model} on {encoder.device}; {len(programs)} programs, {len(pairs)} pairs", flush=True)

    if args.eval_only:
        split_pairs = [p for p in pairs if p.split == args.split]
        t = time.perf_counter()
        metrics = evaluate(chunk_scorer(encoder, programs), split_pairs)
        metrics["seconds"] = round(time.perf_counter() - t)
        print(json.dumps(metrics, indent=2))
        return 0

    rng = random.Random(args.seed)
    examples = mine_examples(programs, pairs, "train", rng)
    val_pairs = [p for p in pairs if p.split == "val"]
    config = TrainConfig(epochs=args.epochs, batch_pairs=args.batch_pairs, lr=args.lr, temperature=args.temperature,
                         max_tokens=args.max_tokens, seed=args.seed, max_steps_per_epoch=args.max_steps_per_epoch,
                         freeze_layers=args.freeze_layers)
    args.out.mkdir(parents=True, exist_ok=True)
    log_path = args.out / "train_log.jsonl"
    with log_path.open("w") as logf:
        def log(record: dict) -> None:
            line = json.dumps(record, default=str)
            logf.write(line + "\n")
            logf.flush()
            print(line, flush=True)

        data_summary = {
            "train_examples": len(examples),
            "with_hard_negative": sum(e.hard_negative is not None for e in examples),
            "train_positive_kinds": collections.Counter(p.kind for p in pairs if p.split == "train" and p.label == 1),
            "val_pairs": collections.Counter(p.kind for p in val_pairs),
        }
        log({"event": "data", **data_summary})
        result = train(encoder, programs, examples, val_pairs, config, args.out, log)
    write_model_card(args.out, config, args.model, data_summary, result, result["history"][0])
    print(json.dumps(result["best"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
