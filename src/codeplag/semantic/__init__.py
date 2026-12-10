"""Stage 3 (semantic): UniXcoder encoder, AST chunking, embedding cache, chunk matching.

    encoder = Encoder()                                    # or Encoder("models/unixcoder-codeplag")
    score_candidates(cohort, candidates, encoder)          # adds sem_sim, sem_max, sem_min_best

torch/transformers are imported only when an Encoder is created.
"""

from .cache import EmbeddingCache
from .chunking import Chunk, approx_tokens, chunk_source
from .encoder import DEFAULT_MODEL, Encoder, pick_device
from .similarity import FEATURES, SemanticProfile, build_profiles, score_candidates, score_pair

__all__ = ["DEFAULT_MODEL", "FEATURES", "Chunk", "EmbeddingCache", "Encoder", "SemanticProfile", "approx_tokens",
           "build_profiles", "chunk_source", "pick_device", "score_candidates", "score_pair"]
