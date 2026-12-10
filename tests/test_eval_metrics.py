import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from codeplag.eval import metrics as m


def test_against_sklearn():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 300)
    s = np.round(rng.random(300) + 0.4 * y, 2)  # ties included
    assert abs(m.roc_auc(s, y) - roc_auc_score(y, s)) < 1e-9
    assert abs(m.average_precision(s, y) - average_precision_score(y, s)) < 1e-9


def test_threshold_metrics():
    s, y = [0.9, 0.8, 0.4, 0.3, 0.1], [1, 0, 1, 0, 0]
    r = m.prf(s, y, 0.5)
    assert (r["tp"], r["fp"], r["fn"], r["tn"]) == (1, 1, 1, 2) and r["precision"] == 0.5
    assert m.precision_at_k(s, y, 2) == 0.5
    rec, t = m.recall_at_fpr(s, y, 0.0)  # no false positives allowed: only 0.9 passes
    assert rec == 0.5 and 0.8 < t <= 0.9


def test_map_at_r_and_reduction():
    emb = np.array([[1, 0], [0.9, 0.1], [0, 1], [0.1, 0.9]], dtype=float)
    assert m.map_at_r(emb, ["a", "a", "b", "b"]) == 1.0
    assert m.reduction_ratio(100, 495) == 0.9
    assert m.ece([0.0, 1.0], [0, 1]) == 0.0
