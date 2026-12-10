"""Uniform records for every dataset: programs and labelled pairs, stored as JSON Lines."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import TypeVar

# Pair kinds
OBFUSCATED = "obfuscated"        # (original, synthetic variant)            label 1
PLAGIARISED = "plagiarised"      # annotated plagiarism from a benchmark      label 1
HARD_NEGATIVE = "hard_negative"  # independent solutions, same problem        label 0
EASY_NEGATIVE = "easy_negative"  # solutions to different problems            label 0
CLONE = "functional_clone"       # BigCloneBench clone                         label 1
NON_CLONE = "non_clone"          # BigCloneBench non-clone                     label 0


@dataclass
class Program:
    id: str
    problem_id: str
    language: str
    source: str
    dataset: str
    family_id: str = ""        # id of the original this program was derived from (itself if original)
    author: str | None = None
    transforms: list[str] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.family_id:
            self.family_id = self.id


@dataclass
class Pair:
    a: str
    b: str
    label: int
    kind: str
    problem_a: str
    problem_b: str
    split: str = ""
    transforms: list[str] = field(default_factory=list)
    level: str | None = None   # IR-Plag disguise level L1-L6

    @property
    def key(self) -> tuple[str, str]:
        return (self.a, self.b) if self.a <= self.b else (self.b, self.a)


T = TypeVar("T", Program, Pair)


def save_jsonl(items: Iterable[Program | Pair], path: str | Path) -> int:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(asdict(item), ensure_ascii=False) + "\n")
            n += 1
    return n


def load_jsonl(path: str | Path, cls: type[T]) -> list[T]:
    names = {f.name for f in fields(cls)}
    with Path(path).open(encoding="utf-8") as f:
        return [cls(**{k: v for k, v in json.loads(line).items() if k in names}) for line in f if line.strip()]
