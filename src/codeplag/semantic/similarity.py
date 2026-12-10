"""Chunk matching (report §Stage 3).

For submissions A and B with chunk embeddings E_A, E_B and cosine matrix M = E_A E_B^T:
  sem_sim       symmetric average of best-match cosines: (mean_i max_j M_ij + mean_j max_i M_ij) / 2
  sem_max       max_ij M_ij  (one function copied into an otherwise different program)
  sem_min_best  smallest best-match cosine over both sides (is *every* function matched?)
The top matching chunk pairs are returned as evidence.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from codeplag.config import SemanticConfig
from codeplag.preprocess import Cohort
from codeplag.types import ChunkMatch, PairScore, Submission

from .cache import EmbeddingCache
from .chunking import Chunk, chunk_source

FEATURES = ("sem_sim", "sem_max", "sem_min_best")


@dataclass
class SemanticProfile:
    chunks: list[Chunk]
    embeddings: np.ndarray  # (n_chunks, d), l2-normalised


def submission_chunks(sub: Submission, encoder, config: SemanticConfig) -> list[Chunk]:
    out = []
    for i, f in enumerate(sub.files):
        out += chunk_source(f.text, sub.language, i, encoder.count_tokens, encoder.max_tokens, config.chunk_overlap)
    return [c for c in out if c.text.strip()]


def build_profiles(cohort: Cohort, encoder, config: SemanticConfig | None = None,
                   cache: EmbeddingCache | None = None, template_threshold: float = 0.97
                   ) -> dict[str, SemanticProfile]:
    """Chunk and embed every comparable submission in one batched pass.

    Chunks nearly identical (cosine >= template_threshold) to a chunk of the instructor's template are
    dropped, like template code in the other stages; a submission keeps at least one chunk.
    """
    config = config or SemanticConfig()
    cache = cache if cache is not None else EmbeddingCache()  # an empty cache is falsy
    subs = cohort.comparable
    chunk_lists = [submission_chunks(s.submission, encoder, config) for s in subs]
    flat = [c.text for cl in chunk_lists for c in cl]
    vectors = cache.embed(encoder, flat)
    template_vecs = None
    if cohort.template is not None:
        tchunks = submission_chunks(cohort.template.submission, encoder, config)
        template_vecs = cache.embed(encoder, [c.text for c in tchunks]) if tchunks else None
    profiles, pos = {}, 0
    for s, cl in zip(subs, chunk_lists):
        emb = vectors[pos : pos + len(cl)]
        pos += len(cl)
        if template_vecs is not None and len(cl) > 1:
            keep = (emb @ template_vecs.T).max(axis=1) < template_threshold
            if keep.any():
                cl, emb = [c for c, k in zip(cl, keep) if k], emb[keep]
        profiles[s.submission.id] = SemanticProfile(cl, emb)
    return profiles


def score_pair(a: SemanticProfile, b: SemanticProfile, top_k: int = 5) -> tuple[dict[str, float], list[ChunkMatch]]:
    if len(a.chunks) == 0 or len(b.chunks) == 0:
        return dict.fromkeys(FEATURES, 0.0), []
    m = a.embeddings @ b.embeddings.T
    best_a, best_b = m.max(axis=1), m.max(axis=0)
    features = {
        "sem_sim": float((best_a.mean() + best_b.mean()) / 2),
        "sem_max": float(m.max()),
        "sem_min_best": float(min(best_a.min(), best_b.min())),
    }
    matches = []
    for i in np.argsort(-best_a)[:top_k]:
        j = int(m[i].argmax())
        ca, cb = a.chunks[i], b.chunks[j]
        matches.append(ChunkMatch(ca.file_index, (ca.start_line, ca.end_line), cb.file_index,
                                  (cb.start_line, cb.end_line), float(m[i, j]), ca.name, cb.name))
    return features, matches


def score_candidates(cohort: Cohort, candidates: list[PairScore], encoder, config: SemanticConfig | None = None,
                     profiles: dict[str, SemanticProfile] | None = None,
                     cache: EmbeddingCache | None = None) -> list[PairScore]:
    """Add semantic features and matching function pairs to every candidate, in place."""
    profiles = profiles if profiles is not None else build_profiles(cohort, encoder, config, cache)
    for pair in candidates:
        features, matches = score_pair(profiles[pair.a], profiles[pair.b])
        pair.features.update(features)
        pair.chunk_matches = matches
    return candidates
