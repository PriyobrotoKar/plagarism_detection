"""Evaluation metrics (Stage 11). Pure numpy; scikit-learn is used only where noted for ROC-AUC/AP."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def _arr(x) -> np.ndarray:
    return np.asarray(x, dtype=float)


def confusion(scores, labels, threshold: float) -> dict:
    s, y = _arr(scores), _arr(labels).astype(int)
    pred = s >= threshold
    tp = int((pred & (y == 1)).sum())
    fp = int((pred & (y == 0)).sum())
    fn = int((~pred & (y == 1)).sum())
    tn = int((~pred & (y == 0)).sum())
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def fbeta(precision: float, recall: float, beta: float) -> float:
    b2 = beta * beta
    return (1 + b2) * precision * recall / (b2 * precision + recall) if precision + recall else 0.0


def prf(scores, labels, threshold: float) -> dict:
    c = confusion(scores, labels, threshold)
    p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 0.0
    r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 0.0
    fpr = c["fp"] / (c["fp"] + c["tn"]) if c["fp"] + c["tn"] else 0.0
    return {"precision": p, "recall": r, "f1": fbeta(p, r, 1), "f0.5": fbeta(p, r, 0.5), "fpr": fpr, **c}


def roc_auc(scores, labels) -> float:
    """Mann-Whitney U with tie correction."""
    s, y = _arr(scores), _arr(labels).astype(int)
    pos, neg = s[y == 1], s[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    allv = np.concatenate([pos, neg])[order]
    ranks = np.empty(len(allv))
    i = 0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        ranks[i:j + 1] = (i + j) / 2 + 1
        i = j + 1
    r = np.empty(len(allv))
    r[order] = ranks
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def average_precision(scores, labels) -> float:
    s, y = _arr(scores), _arr(labels).astype(int)
    if not y.sum():
        return float("nan")
    order = np.argsort(-s, kind="mergesort")
    s, y = s[order], y[order]
    last = np.r_[np.flatnonzero(np.diff(s)), len(s) - 1]  # last index of each group of tied scores
    hits = np.cumsum(y)[last]
    precision = hits / (last + 1)
    recall_step = np.diff(np.r_[0, hits]) / y.sum()
    return float((precision * recall_step).sum())


def precision_at_k(scores, labels, k: int) -> float:
    s, y = _arr(scores), _arr(labels).astype(int)
    top = np.argsort(-s, kind="mergesort")[:k]
    return float(y[top].mean()) if len(top) else float("nan")


def recall_at_fpr(scores, labels, max_fpr: float = 0.01) -> tuple[float, float]:
    """Highest recall with false-positive rate <= max_fpr; returns (recall, threshold)."""
    s, y = _arr(scores), _arr(labels).astype(int)
    neg = np.sort(s[y == 0])[::-1]
    if not len(neg):
        return float("nan"), float("nan")
    allowed = int(np.floor(max_fpr * len(neg)))
    # threshold strictly above the (allowed+1)-th highest negative score
    threshold = np.nextafter(neg[allowed], np.inf) if allowed < len(neg) else -np.inf
    pos = s[y == 1]
    return (float((pos >= threshold).mean()) if len(pos) else float("nan")), float(threshold)


def map_at_r(embeddings: np.ndarray, classes: Sequence) -> float:
    """MAP@R (Musgrave et al.) for retrieval, e.g. POJ-104: for each query, R = same-class count - 1."""
    e = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
    sims = e @ e.T
    np.fill_diagonal(sims, -np.inf)
    cls = np.asarray(classes)
    scores = []
    for i in range(len(cls)):
        r = int((cls == cls[i]).sum()) - 1
        if r <= 0:
            continue
        top = np.argsort(-sims[i])[:r]
        rel = (cls[top] == cls[i]).astype(float)
        scores.append(float((np.cumsum(rel) / np.arange(1, r + 1) * rel).sum() / r))
    return float(np.mean(scores)) if scores else float("nan")


def ece(probs, labels, bins: int = 10) -> float:
    p, y = _arr(probs), _arr(labels)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(total)


def candidate_recall(candidates: set, positives: set) -> float:
    """Share of true plagiarised pairs that survive Stage-1 candidate generation (pairs as frozensets)."""
    return len(positives & candidates) / len(positives) if positives else float("nan")


def reduction_ratio(n_submissions: int, n_candidates: int) -> float:
    total = n_submissions * (n_submissions - 1) / 2
    return 1 - n_candidates / total if total else 0.0


def summary(scores, labels, threshold: float) -> dict:
    out = prf(scores, labels, threshold)
    out.update(roc_auc=roc_auc(scores, labels), average_precision=average_precision(scores, labels),
               recall_at_1pct_fpr=recall_at_fpr(scores, labels, 0.01)[0], threshold=threshold)
    return out
