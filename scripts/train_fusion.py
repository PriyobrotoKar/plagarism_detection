"""Train the fusion classifier on data/processed/features.jsonl (Stage 06).

    .venv/bin/python scripts/train_fusion.py
    .venv/bin/python scripts/train_fusion.py --features data/processed/features_nosem.jsonl --out models/fusion-nosem

Writes models/fusion/{bundle.pkl,bundle.json,report.json}: grid search, calibration (ECE, reliability),
F0.5 threshold, validation and test metrics (overall, per pair kind, per IR-Plag level), and the
score-averaging baseline.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

import numpy as np

from codeplag.fusion.features import FEATURES, LANGS, SEMANTIC
from codeplag.fusion.train import baseline_average, classification_metrics, train_fusion

ROOT = Path(__file__).resolve().parent.parent


def by_group(rows, probs, threshold, key):
    out = {}
    groups = collections.defaultdict(list)
    for i, r in enumerate(rows):
        if r.get(key) is not None:
            groups[r[key]].append(i)
    for g, idx in sorted(groups.items()):
        p, y = probs[idx], np.array([rows[i]["label"] for i in idx])
        flagged = float((p >= threshold).mean())
        out[g] = {"pairs": len(idx), "label": int(y[0]) if len(set(y)) == 1 else "mixed", "flagged_rate": flagged}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--features", type=Path, default=ROOT / "data" / "processed" / "features.jsonl")
    ap.add_argument("--out", type=Path, default=ROOT / "models" / "fusion")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--with-language", action="store_true", help="also use the language one-hot features")
    args = ap.parse_args()
    rows = [json.loads(l) for l in args.features.read_text().splitlines() if l.strip()]
    split = {s: [r for r in rows if r["split"] == s] for s in ("train", "val", "test")}
    labels = {s: np.array([r["label"] for r in v]) for s, v in split.items()}
    has_sem = any("sem_sim" in r for r in rows)
    features = FEATURES if has_sem else tuple(f for f in FEATURES if f not in (*SEMANTIC, "cohort_sem_mean"))
    if not args.with_language:
        # Language one-hots are a dataset shortcut here (all Java comes from IR-Plag, whose independent
        # solutions are unusually similar), not evidence about a pair; the ablation shows no loss without them.
        features = tuple(f for f in features if f not in LANGS)
    print({s: len(v) for s, v in split.items()}, "semantic" if has_sem else "no semantic", flush=True)
    bundle, report = train_fusion(split["train"], labels["train"], split["val"], labels["val"], features,
                                  seed=args.seed, semantic_dropout=0.2 if has_sem else 0.0,
                                  log=lambda r: None)
    test_probs = bundle.predict_proba(split["test"])
    val_probs = bundle.predict_proba(split["val"])
    report["test_metrics"] = classification_metrics(test_probs, labels["test"], bundle.threshold)
    from codeplag.fusion.calibrate import ece
    report["test_ece"] = ece(test_probs, labels["test"])
    report["test_by_kind"] = by_group(split["test"], test_probs, bundle.threshold, "kind")
    report["test_by_level"] = by_group(split["test"], test_probs, bundle.threshold, "level")
    report["val_by_kind"] = by_group(split["val"], val_probs, bundle.threshold, "kind")
    report["baseline_score_average"] = baseline_average(split["val"], labels["val"], split["test"], labels["test"])
    if has_sem:
        nosem = [{**r, **{f: float("nan") for f in (*SEMANTIC, "cohort_sem_mean")}} for r in split["test"]]
        report["test_metrics_semantic_off"] = classification_metrics(bundle.predict_proba(nosem), labels["test"],
                                                                     bundle.threshold)
    importance = dict(zip(features, map(float, bundle.classifier.feature_importances_)))
    report["feature_importance_gain"] = dict(sorted(importance.items(), key=lambda kv: -kv[1]))
    bundle.meta.update(trained_on=str(args.features), test_metrics=report["test_metrics"])
    bundle.save(args.out)
    (args.out / "report.json").write_text(json.dumps(report, indent=2, default=str))
    short = {k: report[k] for k in ("params", "val_ece_raw", "val_ece_calibrated", "threshold", "test_ece")}
    print(json.dumps(short, indent=2))
    print("val ", json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in report["val_metrics"].items()}))
    print("test", json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in report["test_metrics"].items()}))
    b = report["baseline_score_average"]["test"]
    print("baseline test", json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in b.items()}))
    print("test by kind", json.dumps(report["test_by_kind"]))
    print("test by level", json.dumps(report["test_by_level"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
