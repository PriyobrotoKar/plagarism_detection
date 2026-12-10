"""MinHash locality-sensitive hashing for archive search (report §MinHash LSH).

Each fingerprint set is summarised by a MinHash signature of b x r values, split into b bands of r
rows. Two documents become candidates if they agree on every row of at least one band:

    P(candidate | Jaccard J) = 1 - (1 - J^r)^b,       threshold ~ (1/b)^(1/r)

LSH only *shortlists*: every archive candidate is then scored exactly with the same IDF-weighted
measures as cohort pairs, with document frequencies taken over the archive.
"""

from __future__ import annotations

import pickle
from pathlib import Path

from datasketch import MinHash, MinHashLSH

from codeplag.types import PairScore

from .index import FingerprintIndex
from .similarity import candidate_score, lexical_features
from .winnow import Fingerprints

_FORMAT_VERSION = 1


def candidate_probability(jaccard: float, bands: int, rows: int) -> float:
    return 1.0 - (1.0 - jaccard**rows) ** bands


def lsh_threshold(bands: int, rows: int) -> float:
    return (1.0 / bands) ** (1.0 / rows)


def choose_bands_rows(
    min_plagiarised_jaccard: float, num_perm: int = 128, target_recall: float = 0.99
) -> tuple[int, int]:
    """Pick (b, r) with b*r = num_perm that still catches the least similar known plagiarised pair
    with probability >= target_recall, while using as many rows per band as possible (more rows =
    steeper curve = fewer unrelated candidates)."""
    best: tuple[int, int] | None = None
    for rows in range(1, num_perm + 1):
        if num_perm % rows:
            continue
        bands = num_perm // rows
        if candidate_probability(min_plagiarised_jaccard, bands, rows) >= target_recall:
            best = (bands, rows)
    if best is None:
        raise ValueError(
            f"no (b, r) with b*r={num_perm} reaches recall {target_recall} at J={min_plagiarised_jaccard}; "
            "increase num_perm"
        )
    return best


def minhash(hashes: set[int], num_perm: int) -> MinHash:
    m = MinHash(num_perm=num_perm)
    m.update_batch([h.to_bytes(8, "big") for h in sorted(hashes)])
    return m


class ArchiveIndex:
    """Persistent index of past submissions / known online sources.

    Saved with pickle: only load archive files that you created yourself.
    """

    def __init__(self, k: int, w: int, bands: int = 32, rows: int = 4, min_docs_for_idf: int = 10) -> None:
        self.k, self.w = k, w
        self.bands, self.rows = bands, rows
        self.lsh = MinHashLSH(num_perm=bands * rows, params=(bands, rows))
        self.index = FingerprintIndex(min_docs_for_idf)

    @property
    def num_perm(self) -> int:
        return self.bands * self.rows

    def __len__(self) -> int:
        return self.index.n

    def _check(self, fp: Fingerprints) -> None:
        if fp.k != self.k:
            raise ValueError(f"fingerprint k={fp.k} does not match archive k={self.k}")

    def add(self, doc_id: str, fp: Fingerprints) -> None:
        self._check(fp)
        hashes = fp.hashes
        if not hashes:
            return
        self.index.add(doc_id, hashes)
        self.lsh.insert(doc_id, minhash(hashes, self.num_perm))

    def query(self, fp: Fingerprints) -> list[str]:
        self._check(fp)
        if not fp.hashes:
            return []
        return sorted(self.lsh.query(minhash(fp.hashes, self.num_perm)))

    def search(self, doc_id: str, fp: Fingerprints, min_score: float = 0.0) -> list[PairScore]:
        """Archive matches for one submission, scored exactly; ``a`` is the submission, ``b`` the archive doc."""
        hashes = fp.hashes
        results = []
        for other in self.query(fp):
            feats = lexical_features(hashes, self.index.docs[other], self.index.idf)
            if candidate_score(feats) >= min_score:
                results.append(PairScore(a=doc_id, b=other, features=feats))
        results.sort(key=lambda p: -candidate_score(p.features))
        return results

    def save(self, path: str | Path) -> None:
        with open(path, "wb") as f:
            pickle.dump({"version": _FORMAT_VERSION, "archive": self}, f)

    @classmethod
    def load(cls, path: str | Path) -> "ArchiveIndex":
        with open(path, "rb") as f:
            data = pickle.load(f)  # noqa: S301 - archive files are created locally by `save`
        if data.get("version") != _FORMAT_VERSION:
            raise ValueError(f"unsupported archive format {data.get('version')!r}")
        return data["archive"]
