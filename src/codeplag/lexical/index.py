"""Inverted fingerprint index with document frequencies and IDF weights (report §IDF-Weighted Similarity).

    idf(f) = log((n + 1) / (df(f) + 1))

A fingerprint present in every document gets weight 0, so shared boilerplate (input-reading idioms,
the obvious solution to a trivial sub-task) is not evidence of copying.

With very few documents the document frequencies say nothing: with n = 2 every shared fingerprint has
df = 2 and therefore idf = log(3/3) = 0, which would make every pair score 0. Below ``min_docs_for_idf``
documents all weights are therefore 1 (plain Jaccard).
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable


class FingerprintIndex:
    def __init__(self, min_docs_for_idf: int = 10) -> None:
        self.min_docs_for_idf = min_docs_for_idf
        self.postings: dict[int, set[str]] = defaultdict(set)
        self.docs: dict[str, set[int]] = {}

    @classmethod
    def build(cls, docs: dict[str, Iterable[int]], min_docs_for_idf: int = 10) -> "FingerprintIndex":
        index = cls(min_docs_for_idf)
        for doc_id, hashes in docs.items():
            index.add(doc_id, hashes)
        return index

    def add(self, doc_id: str, hashes: Iterable[int]) -> None:
        if doc_id in self.docs:
            raise ValueError(f"duplicate document id {doc_id!r}")
        hs = set(hashes)
        self.docs[doc_id] = hs
        for h in hs:
            self.postings[h].add(doc_id)

    @property
    def n(self) -> int:
        return len(self.docs)

    @property
    def uniform(self) -> bool:
        return self.n < self.min_docs_for_idf

    def df(self, h: int) -> int:
        return len(self.postings.get(h, ()))

    def idf(self, h: int, df: int | None = None) -> float:
        if self.uniform:
            return 1.0
        d = self.df(h) if df is None else df
        return math.log((self.n + 1) / (d + 1))

    def weight(self, doc_id: str) -> float:
        """Total IDF mass of a document's fingerprint set."""
        return sum(self.idf(h) for h in self.docs[doc_id])
