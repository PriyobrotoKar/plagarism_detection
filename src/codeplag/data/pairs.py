"""Pair construction (report §Pair Construction and Splitting).

  positives       (original, obfuscated variant) and annotated plagiarised pairs from benchmarks
  hard negatives  two programs of the same problem from different families (independent solutions);
                  variants are used too, so "obfuscated" is never a shortcut for "plagiarised"
  easy negatives  programs of different problems in the same split
Every pair lies inside one split, because splits are assigned per problem first.
"""

from __future__ import annotations

import random
from collections import defaultdict

from .records import EASY_NEGATIVE, HARD_NEGATIVE, OBFUSCATED, Pair, Program


def build_pairs(
    programs: list[Program],
    split_of: dict[str, str],
    rng: random.Random,
    annotated: list[Pair] | None = None,
    hard_per_positive: float = 1.0,
    easy_per_positive: float = 1.0,
    excluded: set[tuple[str, str]] | None = None,
) -> list[Pair]:
    by_id = {p.id: p for p in programs}
    excluded = {(min(k), max(k)) for k in (excluded or set())}
    pairs: dict[tuple[str, str], Pair] = {}

    def add(pair: Pair) -> bool:
        if pair.key in pairs or pair.key in excluded or pair.a == pair.b:
            return False
        pa, pb = by_id[pair.a].problem_id, by_id[pair.b].problem_id
        if split_of[pa] != split_of[pb]:
            raise ValueError(f"pair {pair.key} crosses splits")
        pair.split = split_of[pa]
        pairs[pair.key] = pair
        return True

    # Positives
    for p in programs:
        if p.family_id != p.id and p.transforms:
            add(Pair(p.family_id, p.id, 1, OBFUSCATED, p.problem_id, p.problem_id, transforms=list(p.transforms)))
    for pair in annotated or []:
        add(pair)
    positives_per_split: defaultdict[str, int] = defaultdict(int)
    for pair in pairs.values():
        positives_per_split[pair.split] += 1

    # Same family = derived from one original: never a negative.
    plagiarised_together = {pair.key for pair in pairs.values() if pair.label == 1}

    by_split_problem: dict[str, dict[str, list[Program]]] = defaultdict(lambda: defaultdict(list))
    for p in programs:
        by_split_problem[split_of[p.problem_id]][p.problem_id].append(p)

    for split, problems in by_split_problem.items():
        target_hard = int(positives_per_split[split] * hard_per_positive)
        target_easy = int(positives_per_split[split] * easy_per_positive)
        multi = [ps for ps in problems.values() if len({p.family_id for p in ps}) >= 2]
        made, attempts = 0, 0
        while multi and made < target_hard and attempts < target_hard * 50:
            attempts += 1
            group = rng.choice(multi)
            a, b = rng.sample(group, 2)
            if a.family_id == b.family_id or tuple(sorted((a.id, b.id))) in plagiarised_together:
                continue
            made += add(Pair(a.id, b.id, 0, HARD_NEGATIVE, a.problem_id, b.problem_id))
        everyone = [p for ps in problems.values() for p in ps]
        made, attempts = 0, 0
        while len(problems) >= 2 and made < target_easy and attempts < target_easy * 50:
            attempts += 1
            a, b = rng.sample(everyone, 2)
            if a.problem_id == b.problem_id:
                continue
            made += add(Pair(a.id, b.id, 0, EASY_NEGATIVE, a.problem_id, b.problem_id))
    return sorted(pairs.values(), key=lambda p: (p.split, p.kind, p.key))
