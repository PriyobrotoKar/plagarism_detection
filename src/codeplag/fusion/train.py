"""Train the fusion classifier: XGBoost with class weighting, a small hyper-parameter search on the
validation set, Platt calibration fitted on out-of-fold training predictions plus validation, and the
F0.5-optimal threshold (validation)."""

from __future__ import annotations

import itertools
import random
from typing import Any

import numpy as np

from .calibrate import Calibrator, ece, reliability
from .features import FEATURES, SEMANTIC, feature_matrix
from .model import FusionBundle, score_average

GRID: dict[str, list[Any]] = {"max_depth": [3, 5], "n_estimators": [200, 500], "learning_rate": [0.05, 0.1], "min_child_weight": [1, 5]}


def fbeta(precision: float, recall: float, beta: float) -> float:
    b2 = beta * beta
    return (1 + b2) * precision * recall / (b2 * precision + recall) if precision + recall else 0.0


def best_threshold(probs: np.ndarray, labels: np.ndarray, beta: float = 0.5) -> tuple[float, dict]:
    """Threshold maximising F-beta (flag if prob >= threshold)."""
    best_t, best = 0.5, {"f": -1.0}
    for t in np.unique(probs):
        pred = probs >= t
        tp = float((pred & (labels == 1)).sum())
        precision = tp / pred.sum() if pred.sum() else 0.0
        recall = tp / (labels == 1).sum() if (labels == 1).sum() else 0.0
        f = fbeta(precision, recall, beta)
        if f > best["f"]:
            best_t, best = float(t), {"f": f, "precision": precision, "recall": recall}
    return best_t, best


def classification_metrics(probs: np.ndarray, labels: np.ndarray, threshold: float) -> dict:
    from sklearn.metrics import average_precision_score, roc_auc_score

    pred = probs >= threshold
    tp = int((pred & (labels == 1)).sum())
    fp = int((pred & (labels == 0)).sum())
    fn = int((~pred & (labels == 1)).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {"precision": precision, "recall": recall, "f1": fbeta(precision, recall, 1), "f0.5": fbeta(precision, recall, 0.5),
            "roc_auc": float(roc_auc_score(labels, probs)), "average_precision": float(average_precision_score(labels, probs)),
            "tp": tp, "fp": fp, "fn": fn, "threshold": threshold}


def with_signal_dropout(rows: list[dict], labels: np.ndarray, rate: float, rng: random.Random):
    """Append copies of `rate` of the rows with the semantic features removed (NaN), so the model also
    works when the semantic stage is switched off (`--no-semantic`)."""
    extra = [i for i in range(len(rows)) if rng.random() < rate]
    dropped = [{**rows[i], **{f: float("nan") for f in (*SEMANTIC, "cohort_sem_mean")}} for i in extra]
    return rows + dropped, np.concatenate([labels, labels[extra]])


def train_fusion(train_rows: list[dict], train_labels: np.ndarray, val_rows: list[dict], val_labels: np.ndarray,
                 features=FEATURES, seed: int = 0, semantic_dropout: float = 0.2, beta: float = 0.5,
                 calibration: str = "platt", oof_folds: int = 5, log=print) -> tuple[FusionBundle, dict]:
    from sklearn.metrics import log_loss
    from xgboost import XGBClassifier

    rng = random.Random(seed)
    rows, labels = with_signal_dropout(train_rows, train_labels, semantic_dropout, rng) if semantic_dropout else (train_rows, train_labels)
    X, Xv = feature_matrix(rows, features), feature_matrix(val_rows, features)
    pos_weight = float((labels == 0).sum() / max(1, (labels == 1).sum()))
    search = []
    best: tuple[float, dict, Any] | None = None
    for values in itertools.product(*GRID.values()):
        params = dict(zip(GRID, values))
        clf = XGBClassifier(**params, scale_pos_weight=pos_weight, subsample=0.9, colsample_bytree=0.9,
                            eval_metric="logloss", random_state=seed, n_jobs=4, tree_method="hist")
        clf.fit(X, labels)
        p = clf.predict_proba(Xv)[:, 1]
        loss = float(log_loss(val_labels, np.clip(p, 1e-6, 1 - 1e-6)))
        search.append({**params, "val_logloss": loss})
        log({"event": "grid", **params, "val_logloss": round(loss, 4)})
        if best is None or loss < best[0]:
            best = (loss, params, clf)
    assert best is not None
    _, params, clf = best
    raw_val = clf.predict_proba(Xv)[:, 1]
    # Calibration data: validation plus out-of-fold predictions on the training set (more, and harder,
    # examples than the nearly separable validation set alone).
    cal_scores, cal_labels = raw_val, val_labels
    if oof_folds > 1:
        from sklearn.model_selection import StratifiedKFold

        Xt = feature_matrix(train_rows, features)
        oof = np.zeros(len(train_rows))
        folds = StratifiedKFold(oof_folds, shuffle=True, random_state=seed)
        for fit_idx, held in folds.split(Xt, train_labels):
            fit_rows, fit_y = [train_rows[i] for i in fit_idx], train_labels[fit_idx]
            if semantic_dropout:
                fit_rows, fit_y = with_signal_dropout(fit_rows, fit_y, semantic_dropout, random.Random(seed))
            m = XGBClassifier(**params, scale_pos_weight=pos_weight, subsample=0.9, colsample_bytree=0.9,
                              eval_metric="logloss", random_state=seed, n_jobs=4, tree_method="hist")
            m.fit(feature_matrix(fit_rows, features), fit_y)
            oof[held] = m.predict_proba(Xt[held])[:, 1]
        cal_scores, cal_labels = np.concatenate([oof, raw_val]), np.concatenate([train_labels, val_labels])
    calibrator = Calibrator(calibration).fit(cal_scores, cal_labels)
    val_probs = calibrator(raw_val)
    threshold, at = best_threshold(val_probs, val_labels, beta)
    report = {
        "params": params, "scale_pos_weight": pos_weight, "search": search,
        "calibration": {"method": calibration, "data": f"{oof_folds}-fold out-of-fold train + val" if oof_folds > 1 else "val",
                        "pairs": len(cal_labels)},
        "val_ece_raw": ece(raw_val, val_labels), "val_ece_calibrated": ece(val_probs, val_labels),
        "val_reliability": reliability(val_probs, val_labels),
        "threshold": threshold, "val_at_threshold": at,
        "val_metrics": classification_metrics(val_probs, val_labels, threshold),
    }
    bundle = FusionBundle(clf, calibrator, threshold, tuple(features), meta={"params": params})
    return bundle, report


def baseline_average(val_rows, val_labels, test_rows, test_labels, beta: float = 1.0) -> dict:
    """Score-averaging baseline: mean of S_lex, S_gst, S_ast, S_sem with the threshold tuned on validation."""
    w = {k: 1.0 for k in ("lex_jaccard_idf", "struct_gst", "struct_ast_dice", "sem_sim")}
    sv, st = score_average(val_rows, w), score_average(test_rows, w)
    threshold, _ = best_threshold(sv, val_labels, beta)
    return {"threshold": threshold, "val": classification_metrics(sv, val_labels, threshold),
            "test": classification_metrics(st, test_labels, threshold)}
