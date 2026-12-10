"""Stage 1 (lexical): rolling hash, winnowing, IDF-weighted Jaccard/containment, MinHash LSH.

Typical use::

    cohort = preprocess_cohort(load_submissions("subs.zip"))
    result = generate_candidates(cohort)          # result.candidates -> list[PairScore]
"""

from .candidates import LexicalResult, compare_pair, fingerprint_cohort, generate_candidates
from .hashing import kgram_hashes, token_id
from .index import FingerprintIndex
from .lsh import ArchiveIndex, candidate_probability, choose_bands_rows, lsh_threshold
from .similarity import FEATURES, candidate_score, lexical_features
from .winnow import Fingerprints, fingerprint, winnow

__all__ = [
    "FEATURES",
    "ArchiveIndex",
    "FingerprintIndex",
    "Fingerprints",
    "LexicalResult",
    "candidate_probability",
    "candidate_score",
    "choose_bands_rows",
    "compare_pair",
    "fingerprint",
    "fingerprint_cohort",
    "generate_candidates",
    "kgram_hashes",
    "lexical_features",
    "lsh_threshold",
    "token_id",
    "winnow",
]
