"""Stable token ids and Karp-Rabin rolling hashes over token k-grams.

Hashes must be identical across runs and machines (an archive index is saved to disk), so token ids
come from BLAKE2b, never from Python's randomised ``hash()``.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache

MOD = (1 << 61) - 1  # Mersenne prime: hashes fit in 61 bits
BASE = 1_000_003


@lru_cache(maxsize=65536)
def token_id(kind: str) -> int:
    digest = hashlib.blake2b(kind.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") % MOD


def kgram_hashes(kinds: list[str], k: int) -> list[int]:
    """Hash of every contiguous k-gram: h_i = sum_j id(t_{i+j}) * BASE^(k-1-j)  (mod 2^61-1)."""
    n = len(kinds)
    if n < k:
        return []
    ids = [token_id(t) for t in kinds]
    top = pow(BASE, k - 1, MOD)
    h = 0
    for v in ids[:k]:
        h = (h * BASE + v) % MOD
    out = [h]
    for i in range(k, n):
        h = ((h - ids[i - k] * top) * BASE + ids[i]) % MOD
        out.append(h)
    return out
