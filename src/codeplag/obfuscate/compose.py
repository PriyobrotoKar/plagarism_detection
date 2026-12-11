"""Random composition of 1-5 transforms (report §Synthetic Obfuscation).

Each variant is labelled with the ordered list of transforms that were actually applied. A step that
has no site in the current program, or whose output no longer parses, is skipped and another
transform is tried, so the requested count is reached whenever enough transforms apply.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from codeplag.types import Language

from .base import Source
from .transforms import TRANSFORMS
from .verify import Outcome, Verification, verify


@dataclass
class Variant:
    source: str
    transforms: list[str]
    verification: Verification | None = None

    @property
    def clone_type(self) -> int:
        return max((TRANSFORMS[t].clone_type for t in self.transforms), default=0)


def obfuscate(
    source: str,
    language: Language | str,
    rng: random.Random,
    n_transforms: int | None = None,
    allowed: list[str] | None = None,
) -> Variant:
    language = Language(language)
    n = n_transforms if n_transforms is not None else rng.randint(1, 5)
    ids = list(allowed or TRANSFORMS)
    rng.shuffle(ids)
    original_broken = Source(source, language).has_errors()
    current, applied = source, list[str]()
    for tid in ids:
        if len(applied) == n:
            break
        out = TRANSFORMS[tid].apply(current, language, rng)
        if out is None or (Source(out, language).has_errors() and not original_broken):
            continue
        current = out
        applied.append(tid)
    return Variant(current, applied)


def generate_variants(
    source: str,
    language: Language | str,
    count: int,
    rng: random.Random,
    verify_behaviour: bool = True,
    inputs: list[str] | None = None,
    keep_unverifiable: bool = True,
) -> list[Variant]:
    """Generate `count` attempts; return those that verified (and unverifiable ones if requested).

    Variants that fail verification are always discarded (report: "Variants that fail are discarded").
    """
    language = Language(language)
    out = []
    for _ in range(count):
        v = obfuscate(source, language, rng)
        if not v.transforms or v.source == source:
            continue
        if verify_behaviour:
            v.verification = verify(source, v.source, language, inputs, rng)
            if v.verification.outcome is Outcome.FAILED:
                continue
            if v.verification.outcome is Outcome.UNVERIFIABLE and not keep_unverifiable:
                continue
        out.append(v)
    return out
