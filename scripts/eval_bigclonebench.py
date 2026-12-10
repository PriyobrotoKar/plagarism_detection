"""Exp 1 (cross-dataset): the fusion model on BigCloneBench, a dataset it never saw in training or tuning.

    .venv/bin/python scripts/eval_bigclonebench.py --pairs 2000

Samples a label-balanced set of pairs from the BigCloneBench (CodeXGLUE) test split, computes pair
features with the fine-tuned encoder in one cohort, and scores them with models/fusion at its deployed
threshold, plus the single-signal and average baselines (thresholds tuned on a separate sample from the
BigCloneBench validation split, so the baselines get an in-domain advantage the fusion model does not).
Writes experiments/results/exp1_bigclonebench.csv.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np

from codeplag.data import Pair, Program, load_jsonl
from codeplag.eval import metrics as M
from codeplag.fusion.dataset import dataset_features
from codeplag.fusion.model import FusionBundle, score_average
from codeplag.fusion.train import best_threshold

ROOT = Path(__file__).resolve().parent.parent
SIGNALS = {"winnowing (lex_jaccard_idf)": "lex_jaccard_idf", "GST": "struct_gst", "AST dice": "struct_ast_dice",
           "UniXcoder (sem_sim)": "sem_sim"}


def sample(path: Path, split: str, n: int, rng: random.Random) -> list[Pair]:
    pos, neg = [], []
    with path.open() as f:
        for line in f:
            if f'"split": "{split}"' not in line:
                continue
            p = Pair(**json.loads(line))
            (pos if p.label else neg).append(p)
    return rng.sample(pos, min(n // 2, len(pos))) + rng.sample(neg, min(n // 2, len(neg)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pairs", type=int, default=2000)
    ap.add_argument("--encoder", default=str(ROOT / "models" / "unixcoder-codeplag"))
    ap.add_argument("--model", type=Path, default=ROOT / "models" / "fusion")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    data = ROOT / "data" / "processed"
    rng = random.Random(args.seed)
    test, val = (sample(data / "bigclonebench_pairs.jsonl", s, args.pairs, rng) for s in ("test", "valid"))
    if not val:
        val = sample(data / "bigclonebench_pairs.jsonl", "val", args.pairs, rng)
    need = {x for p in test + val for x in (p.a, p.b)}
    programs = {p.id: p for p in load_jsonl(data / "bigclonebench_programs.jsonl", Program) if p.id in need}
    from codeplag.semantic import EmbeddingCache, Encoder

    encoder = Encoder(args.encoder, batch_size=32)
    cache = EmbeddingCache(data / "embeddings_bcb.npz")
    rows = {name: dataset_features(programs, pairs, encoder, cache) for name, pairs in (("test", test), ("val", val))}
    cache.save()
    bundle = FusionBundle.load(args.model)
    yt, yv = (np.array([r["label"] for r in rows[s]]) for s in ("test", "val"))
    out = [{"system": "hybrid fusion (ours, no BCB tuning)", **M.summary(bundle.predict_proba(rows["test"]), yt, bundle.threshold)}]
    w = {k: 1.0 for k in ("lex_jaccard_idf", "struct_gst", "struct_ast_dice", "sem_sim")}
    candidates = {"score average": lambda r: score_average(r, w),
                  **{n: (lambda r, k=k: np.nan_to_num(np.array([x.get(k, np.nan) for x in r], dtype=float)))
                     for n, k in SIGNALS.items()}}
    for name, f in candidates.items():
        t, _ = best_threshold(f(rows["val"]), yv, 1.0)
        out.append({"system": f"{name} (threshold tuned on BCB val)", **M.summary(f(rows["test"]), yt, t)})
    pf = bundle.predict_proba(rows["test"])
    t_bcb, _ = best_threshold(bundle.predict_proba(rows["val"]), yv, 1.0)
    out.append({"system": "hybrid fusion, threshold re-tuned on BCB val", **M.summary(pf, yt, t_bcb)})
    from run_experiments import write_csv  # same CSV conventions

    write_csv("exp1_bigclonebench.csv", [{**r, "pairs": len(yt), "positives": int(yt.sum())} for r in out])
    for r in out:
        print(f"{r['system']:52s} P={r['precision']:.3f} R={r['recall']:.3f} F1={r['f1']:.3f} AUC={r['roc_auc']:.4f}")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main())
