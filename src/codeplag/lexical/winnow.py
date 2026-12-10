"""Winnowing fingerprint selection (Schleimer et al. 2003; report Algorithm 1).

From every window of ``w`` consecutive k-gram hashes the minimum (rightmost on ties) is selected.
Guarantee: any token run of length >= w + k - 1 shared by two documents yields a common fingerprint,
and runs shorter than k are never matched.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .hashing import kgram_hashes


@dataclass
class Fingerprints:
    """Selected fingerprints of one document: hash -> token positions where its k-gram starts."""

    k: int
    positions: dict[int, list[int]] = field(default_factory=dict)
    n_tokens: int = 0

    @property
    def hashes(self) -> set[int]:
        return set(self.positions)

    def __len__(self) -> int:
        return len(self.positions)

    def discard(self, hashes: set[int]) -> None:
        for h in hashes:
            self.positions.pop(h, None)


def winnow(hashes: list[int], w: int) -> list[tuple[int, int]]:
    """Return selected (hash, position) pairs.

    Documents with fewer than ``w`` k-grams still get one fingerprint (their global minimum), so short
    programs are not invisible to the lexical stage.
    """
    n = len(hashes)
    if n == 0:
        return []
    if n < w:
        p = min(range(n), key=lambda i: (hashes[i], -i))  # rightmost minimum
        return [(hashes[p], p)]
    selected: list[tuple[int, int]] = []
    last = -1
    for j in range(n - w + 1):
        p = j
        best = hashes[j]
        for i in range(j + 1, j + w):
            if hashes[i] <= best:  # <= keeps the rightmost minimum
                best = hashes[i]
                p = i
        if p != last:
            selected.append((best, p))
            last = p
    return selected


def fingerprint(kinds: list[str], k: int, w: int) -> Fingerprints:
    fp = Fingerprints(k=k, n_tokens=len(kinds))
    for h, pos in winnow(kgram_hashes(kinds, k), w):
        fp.positions.setdefault(h, []).append(pos)
    return fp
