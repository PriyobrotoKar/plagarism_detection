"""Split by problem (report §Pair Construction and Splitting).

No problem that appears in the test set has any program in the training set, and an original and all
its variants share a problem, so they always land in the same split.
"""

from __future__ import annotations

import random
from collections.abc import Iterable

SPLITS = ("train", "val", "test")


def split_problems(problem_ids: Iterable[str], ratios: tuple[float, float, float] = (0.70, 0.15, 0.15),
                   seed: int = 0) -> dict[str, str]:
    problems = sorted(set(problem_ids))
    if abs(sum(ratios) - 1.0) > 1e-9:
        raise ValueError("ratios must sum to 1")
    random.Random(seed).shuffle(problems)
    n = len(problems)
    n_train = round(ratios[0] * n)
    n_val = round(ratios[1] * n)
    if n >= 3:  # keep every split non-empty
        n_train = min(max(n_train, 1), n - 2)
        n_val = min(max(n_val, 1), n - n_train - 1)
    assignment = {}
    for i, p in enumerate(problems):
        assignment[p] = "train" if i < n_train else "val" if i < n_train + n_val else "test"
    return assignment
