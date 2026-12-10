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


def split_problems_by_dataset(problems: Iterable[tuple[str, str]],
                              ratios: tuple[float, float, float] = (0.70, 0.15, 0.15),
                              seed: int = 0) -> dict[str, str]:
    """Split each dataset's problems separately, from (dataset, problem_id) pairs.

    A small dataset (IR-Plag has 7 problems) split together with a large one (POJ-104 has 104) can
    end up with no problem in val or test; split separately it gets about 5/1/1.
    """
    by_dataset: dict[str, set[str]] = {}
    owner: dict[str, str] = {}
    for dataset, problem in problems:
        if owner.setdefault(problem, dataset) != dataset:
            raise ValueError(f"problem {problem} appears in datasets {owner[problem]} and {dataset}")
        by_dataset.setdefault(dataset, set()).add(problem)
    assignment: dict[str, str] = {}
    for dataset in sorted(by_dataset):
        assignment.update(split_problems(by_dataset[dataset], ratios, seed))
    return assignment
