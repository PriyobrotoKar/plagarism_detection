import math
import random

import numpy as np
import pytest

from codeplag.fusion import (
    FEATURES,
    HeuristicModel,
    add_percentiles,
    cohort_sem_mean,
    ece,
    feature_matrix,
    load_model,
    reliability,
    score_average,
)
from codeplag.fusion.train import best_threshold, fbeta, train_fusion, with_signal_dropout
from codeplag.semantic.similarity import SemanticProfile
from codeplag.types import PairScore


def synthetic_rows(n, rng):
    rows, labels = [], []
    for _ in range(n):
        y = int(rng.random() < 0.4)
        base = 0.75 if y else 0.3
        r = {f: float("nan") for f in FEATURES}
        for f in ("lex_jaccard_idf", "struct_gst", "struct_ast_dice", "sem_sim", "struct_cf_similarity"):
            r[f] = min(1.0, max(0.0, rng.gauss(base, 0.15)))
        r["lang_python"], r["size_ratio"] = 1.0, rng.random()
        rows.append(r)
        labels.append(y)
    return rows, np.array(labels)


def test_metrics_helpers():
    assert fbeta(1.0, 0.5, 0.5) == pytest.approx(1.25 * 0.5 / (0.25 + 0.5))
    probs, labels = np.array([0.9, 0.8, 0.4, 0.1]), np.array([1, 1, 0, 0])
    t, at = best_threshold(probs, labels)
    assert 0.4 < t <= 0.8 and at["f"] == 1.0
    assert ece(np.array([0.95] * 20), np.array([1] * 19 + [0])) == pytest.approx(0.0, abs=1e-9)
    assert ece(np.array([0.9] * 10), np.zeros(10)) == pytest.approx(0.9)
    assert sum(r["count"] for r in reliability(np.linspace(0, 1, 50), np.ones(50))) == 50


def test_heuristic_fallback_ignores_missing_signals():
    rows = [{"lex_jaccard_idf": 1.0, "struct_gst": 1.0, "struct_ast_dice": 1.0, "sem_sim": float("nan")}]
    assert score_average(rows)[0] == pytest.approx(1.0)
    model = load_model(None)
    assert isinstance(model, HeuristicModel) and not model.calibrated
    assert sum(model.explain(rows)[0].values()) == pytest.approx(1.0)


def test_cohort_sem_mean_matches_definition():
    rng = np.random.default_rng(0)
    vecs = rng.normal(size=(5, 8))
    vecs /= np.linalg.norm(vecs, axis=1, keepdims=True)
    profiles = {str(i): SemanticProfile([], v[None, :]) for i, v in enumerate(vecs)}
    brute = np.mean([vecs[i] @ vecs[j] for i in range(5) for j in range(5) if i != j])
    assert cohort_sem_mean(profiles) == pytest.approx(brute, abs=1e-6)


def test_percentiles():
    pairs = [PairScore("a", str(i), features={"lex_jaccard_idf": v}) for i, v in enumerate([0.1, 0.5, 0.9, 0.5])]
    add_percentiles(pairs)
    assert [p.features["pct_lex_jaccard_idf"] for p in pairs] == [0.25, 0.75, 1.0, 0.75]
    assert "pct_sem_sim" not in pairs[0].features


def test_signal_dropout_adds_rows_without_semantic():
    rows, labels = synthetic_rows(100, random.Random(0))
    more, more_labels = with_signal_dropout(rows, labels, 0.5, random.Random(1))
    assert len(more) == len(more_labels) > 100
    assert all(math.isnan(r["sem_sim"]) for r in more[100:])


def test_train_save_load_explain(tmp_path):
    rng = random.Random(0)
    tr, ytr = synthetic_rows(400, rng)
    va, yva = synthetic_rows(200, rng)
    import codeplag.fusion.train as T

    T.GRID = {"max_depth": [2], "n_estimators": [50], "learning_rate": [0.1], "min_child_weight": [1]}
    bundle, report = train_fusion(tr, ytr, va, yva, log=lambda r: None)
    assert report["val_metrics"]["roc_auc"] > 0.95
    assert report["val_ece_calibrated"] <= report["val_ece_raw"] + 1e-9
    bundle.save(tmp_path)
    loaded = load_model(tmp_path)
    probs = loaded.predict_proba(va)
    assert np.allclose(probs, bundle.predict_proba(va)) and ((0 <= probs) & (probs <= 1)).all()
    shap = loaded.explain(va[:3])
    assert set(shap[0]) == set(FEATURES)
    # the model still works with the semantic signal switched off
    nosem = [{**r, "sem_sim": float("nan")} for r in va]
    assert np.isfinite(loaded.predict_proba(nosem)).all()
    assert feature_matrix(va[:2]).shape == (2, len(FEATURES))
