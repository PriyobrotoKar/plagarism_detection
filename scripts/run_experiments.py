"""Stage 11 experiments on the held-out test split (pre-registered protocol, report §Results).

    .venv/bin/python scripts/run_experiments.py                       # all experiments
    .venv/bin/python scripts/run_experiments.py --only overall robustness

Inputs: data/processed/features.jsonl (scripts/build_features.py with the fine-tuned encoder),
optionally data/processed/features_pretrained.jsonl (same, pre-trained UniXcoder) for the fine-tuning
ablation, models/fusion (scripts/train_fusion.py), and optionally data/processed/external_scores.jsonl
(scripts/eval_external_baselines.py: the real JPlag and Dolos tools). Writes experiments/results/*.csv and summary.json.

Operating points: every system's threshold is chosen on the validation split (fusion: F0.5, single
signals and the average: F1), then applied unchanged to test. "Recall at 1% FPR" uses all test
negatives (hard and easy) to set the threshold for each system.
"""

from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

from codeplag.eval import metrics as M
from codeplag.fusion.features import GROUPS, SEMANTIC
from codeplag.fusion.model import FusionBundle, score_average
from codeplag.fusion.train import best_threshold, train_fusion

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "experiments" / "results"
SIGNALS = {"winnowing (lex_jaccard_idf)": "lex_jaccard_idf", "GST": "struct_gst", "AST dice": "struct_ast_dice",
           "control flow": "struct_cf_similarity", "UniXcoder (sem_sim)": "sem_sim",
           "JPlag 6.3 (tool)": "ext_jplag_avg", "Dolos 2.10 (tool)": "ext_dolos"}


def load(path: Path) -> dict[str, list[dict]]:
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    return {s: [r for r in rows if r["split"] == s] for s in ("train", "val", "test")}


def add_external(split: dict[str, list[dict]], path: Path) -> None:
    """Attach JPlag/Dolos scores (absent for the training split: those systems are only evaluated)."""
    if not path.exists():
        return
    ext = {}
    for line in path.read_text().splitlines():
        r = json.loads(line)
        ext[frozenset((r["a"], r["b"]))] = r
    for rows in split.values():
        for r in rows:
            e = ext.get(frozenset((r["a"], r["b"])))
            if e is not None:
                r["ext_jplag_avg"], r["ext_dolos"] = e["jplag_avg"], e["dolos"]
                for k, v in e.items():
                    if k.startswith("jplag_avg_t"):
                        r["ext_" + k] = v
    # JPlag with its minimum match length chosen on validation (F1 at the F1-best threshold)
    variants = sorted({k for r in split["val"] for k in r if k.startswith("ext_jplag_avg_t")})
    if variants:
        yv = labels(split["val"])
        best = max(variants, key=lambda k: best_threshold(np.nan_to_num(column(split["val"], k)), yv, 1.0)[1]["f"])
        SIGNALS[f"JPlag 6.3, min match {best.rsplit('_t', 1)[1]} tokens (tuned on val)"] = best


def labels(rows) -> np.ndarray:
    return np.array([r["label"] for r in rows])


def write_csv(name: str, rows: list[dict]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with (OUT / name).open("w", newline="") as f:
        w = csv.DictWriter(f, keys, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (round(v, 4) if isinstance(v, float) and math.isfinite(v) else v) for k, v in r.items()})
    print(f"wrote {OUT / name} ({len(rows)} rows)", flush=True)


def column(rows, key) -> np.ndarray:
    return np.array([r.get(key, float("nan")) for r in rows], dtype=float)


def systems(split, bundle: FusionBundle, nosem: FusionBundle | None) -> dict[str, tuple[np.ndarray, np.ndarray, float]]:
    """name -> (val scores, test scores, threshold chosen on val)."""
    out = {}
    yv = labels(split["val"])
    out["hybrid fusion (ours)"] = (bundle.predict_proba(split["val"]), bundle.predict_proba(split["test"]), bundle.threshold)
    if nosem is not None:
        out["fusion without semantic"] = (nosem.predict_proba(split["val"]), nosem.predict_proba(split["test"]), nosem.threshold)
    w = {k: 1.0 for k in ("lex_jaccard_idf", "struct_gst", "struct_ast_dice", "sem_sim")}
    sv, st = score_average(split["val"], w), score_average(split["test"], w)
    out["score average"] = (sv, st, best_threshold(sv, yv, 1.0)[0])
    for name, key in SIGNALS.items():
        if np.isnan(column(split["test"], key)).all():
            continue
        sv, st = np.nan_to_num(column(split["val"], key)), np.nan_to_num(column(split["test"], key))
        out[name] = (sv, st, best_threshold(sv, yv, 1.0)[0])
    return out


def exp_overall(split, systems_) -> list[dict]:
    test = split["test"]
    out = []
    for dataset in ("all", *sorted({r["dataset"] for r in test})):
        idx = [i for i, r in enumerate(test) if dataset == "all" or r["dataset"] == dataset]
        y = labels(test)[idx]
        for name, (_, st, t) in systems_.items():
            s = st[idx]
            out.append({"dataset": dataset, "system": name, "pairs": len(idx), "positives": int(y.sum()),
                        **M.summary(s, y, t)})
    return out


def exp_robustness(split, systems_) -> list[dict]:
    """Recall per disguise (transform, number of transforms, IR-Plag level), at each system's
    validation threshold and at 1% FPR against all test negatives."""
    test = split["test"]
    y = labels(test)
    groups: dict[tuple[str, str], list[int]] = collections.defaultdict(list)
    for i, r in enumerate(test):
        if r["label"] != 1:
            continue
        if r["kind"] == "obfuscated":
            ts = r.get("transforms") or []
            for t in set(ts):
                groups[("transform", t)].append(i)
            groups[("n_transforms", str(len(ts)))].append(i)
        if r.get("level") is not None:
            groups[("irplag_level", str(r["level"]))].append(i)
        groups[("kind", r["kind"])].append(i)
    neg = np.flatnonzero(y == 0)
    out = []
    for name, (_, st, t) in systems_.items():
        _, t1 = M.recall_at_fpr(st, y, 0.01)
        for (gtype, g), idx in sorted(groups.items()):
            s = st[idx]
            out.append({"system": name, "group_type": gtype, "group": g, "positives": len(idx),
                        "recall_at_threshold": float((s >= t).mean()), "recall_at_1pct_fpr": float((s >= t1).mean()),
                        "test_fpr_at_threshold": float((st[neg] >= t).mean())})
    return out


def exp_false_positives(split, systems_) -> list[dict]:
    test = split["test"]
    out = []
    for name, (_, st, t) in systems_.items():
        for kind in ("hard_negative", "easy_negative"):
            for dataset in ("all", *sorted({r["dataset"] for r in test})):
                idx = [i for i, r in enumerate(test) if r["kind"] == kind and (dataset == "all" or r["dataset"] == dataset)]
                if not idx:
                    continue
                s = st[idx]
                out.append({"system": name, "negatives": kind, "dataset": dataset, "pairs": len(idx),
                            "fpr_at_threshold": float((s >= t).mean()), "false_positives": int((s >= t).sum()),
                            "score_p50": float(np.median(s)), "score_p95": float(np.quantile(s, 0.95)),
                            "score_max": float(s.max())})
    return out


def _evaluate_bundle(name, b: FusionBundle, split, extra=None) -> dict:
    yt = labels(split["test"])
    pt = b.predict_proba(split["test"])
    hard = [i for i, r in enumerate(split["test"]) if r["kind"] != "easy_negative"]
    return {"variant": name, **(extra or {}), "features": len(b.feature_names), **M.summary(pt, yt, b.threshold),
            "roc_auc_vs_hard_negatives": M.roc_auc(pt[hard], yt[hard]), "test_ece": M.ece(pt, yt)}


def exp_ablation(split, bundle, pretrained_split=None, seed=0) -> list[dict]:
    ytr, yv = labels(split["train"]), labels(split["val"])
    out = [_evaluate_bundle("full model", bundle, split)]
    for group, feats in GROUPS.items():
        if not any(f in bundle.feature_names for f in feats):  # e.g. language: not used by the model
            keep = (*bundle.feature_names, *feats)
            b, _ = train_fusion(split["train"], ytr, split["val"], yv, keep, seed=seed, log=lambda r: None)
            out.append(_evaluate_bundle(f"with {group} features", b, split, {"dropped": f"+{group}"}))
            continue
        keep = tuple(f for f in bundle.feature_names if f not in feats)
        b, _ = train_fusion(split["train"], ytr, split["val"], yv, keep, seed=seed,
                            semantic_dropout=0.2 if any(f in keep for f in SEMANTIC) else 0.0, log=lambda r: None)
        out.append(_evaluate_bundle(f"without {group}", b, split, {"dropped": group}))
    if pretrained_split is not None:
        b, _ = train_fusion(pretrained_split["train"], labels(pretrained_split["train"]), pretrained_split["val"],
                            labels(pretrained_split["val"]), bundle.feature_names, seed=seed, log=lambda r: None)
        out.append(_evaluate_bundle("pre-trained encoder (no contrastive fine-tuning)", b, pretrained_split,
                                    {"dropped": "fine-tuning"}))
    for only in ("lexical", "structural", "semantic"):
        feats = tuple(f for f in bundle.feature_names if f in GROUPS[only] or f in GROUPS["size"] or f in GROUPS["language"])
        b, _ = train_fusion(split["train"], ytr, split["val"], yv, feats, seed=seed, semantic_dropout=0.0, log=lambda r: None)
        out.append(_evaluate_bundle(f"only {only} (+size, language)", b, split, {"dropped": f"all but {only}"}))
    return out


def exp_calibration(split, bundle) -> list[dict]:
    from codeplag.fusion.calibrate import reliability

    out = []
    for s in ("val", "test"):
        for b in reliability(bundle.predict_proba(split[s]), labels(split[s])):
            out.append({"split": s, **b})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--features", type=Path, default=ROOT / "data" / "processed" / "features.jsonl")
    ap.add_argument("--pretrained-features", type=Path, default=ROOT / "data" / "processed" / "features_pretrained.jsonl")
    ap.add_argument("--model", type=Path, default=ROOT / "models" / "fusion")
    ap.add_argument("--nosem-model", type=Path, default=ROOT / "models" / "fusion-nosem")
    ap.add_argument("--external", type=Path, default=ROOT / "data" / "processed" / "external_scores.jsonl")
    ap.add_argument("--only", nargs="*", default=["overall", "robustness", "false_positives", "ablation", "calibration"])
    args = ap.parse_args()

    split = load(args.features)
    add_external(split, args.external)
    bundle = FusionBundle.load(args.model)
    nosem = FusionBundle.load(args.nosem_model) if (args.nosem_model / "bundle.pkl").exists() else None
    sys_ = systems(split, bundle, nosem)
    summary = {}
    if "overall" in args.only:
        rows = exp_overall(split, sys_)
        write_csv("exp1_overall.csv", rows)
        summary["overall"] = {r["system"]: {k: r[k] for k in ("precision", "recall", "f1", "f0.5", "roc_auc", "recall_at_1pct_fpr")}
                              for r in rows if r["dataset"] == "all"}
    if "robustness" in args.only:
        write_csv("exp2_robustness.csv", exp_robustness(split, sys_))
    if "false_positives" in args.only:
        rows = exp_false_positives(split, sys_)
        write_csv("exp3_false_positives.csv", rows)
        summary["hard_negative_fpr"] = {r["system"]: r["fpr_at_threshold"] for r in rows
                                        if r["negatives"] == "hard_negative" and r["dataset"] == "all"}
    if "ablation" in args.only:
        pre = load(args.pretrained_features) if args.pretrained_features.exists() else None
        rows = exp_ablation(split, bundle, pre)
        write_csv("exp4_ablation.csv", rows)
        summary["ablation"] = {r["variant"]: {k: r[k] for k in ("f1", "f0.5", "roc_auc", "recall_at_1pct_fpr")} for r in rows}
    if "calibration" in args.only:
        write_csv("calibration_reliability.csv", exp_calibration(split, bundle))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print(json.dumps(summary, indent=2, default=lambda v: round(float(v), 4)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
