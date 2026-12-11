"""Embedding cache: each text is embedded once per model, keyed by a hash of (model fingerprint, text)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np


class EmbeddingCache:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self._vectors: dict[str, np.ndarray] = {}
        self.hits = self.misses = 0
        if self.path is not None and self.path.exists():
            with np.load(self.path) as data:
                self._vectors = dict(zip(data["keys"].tolist(), data["vectors"]))

    @staticmethod
    def key(fingerprint: str, text: str) -> str:
        return hashlib.sha256(f"{fingerprint}\0{text}".encode()).hexdigest()

    def embed(self, encoder, texts: list[str]) -> np.ndarray:
        """Embeddings for `texts`, computing only those not cached (duplicates computed once)."""
        keys = [self.key(encoder.fingerprint, t) for t in texts]
        missing = {k: t for k, t in zip(keys, texts) if k not in self._vectors}
        self.hits += len(texts) - len(missing)
        self.misses += len(missing)
        if missing:
            vectors = encoder.embed(list(missing.values()))
            self._vectors.update(zip(missing.keys(), vectors))
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        return np.stack([self._vectors[k] for k in keys])

    def __len__(self) -> int:
        return len(self._vectors)

    def save(self, path: str | Path | None = None) -> None:
        path = Path(path or self.path or "")
        if not path.name:
            raise ValueError("no path given for the embedding cache")
        path.parent.mkdir(parents=True, exist_ok=True)
        keys = list(self._vectors)
        vectors = np.stack([self._vectors[k] for k in keys]) if keys else np.zeros((0, 0), np.float32)
        tmp = path.with_suffix(".tmp.npz")
        np.savez(tmp, keys=np.array(keys), vectors=vectors)
        tmp.replace(path)
