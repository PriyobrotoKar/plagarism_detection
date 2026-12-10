"""Stage 2 (structural): Greedy String Tiling, AST subtree hashing, control-flow skeletons.

Typical use::

    lexical = generate_candidates(cohort)
    score_candidates(cohort, lexical.candidates)   # adds struct_* features and GST tiles
"""

from .ast_hash import SubtreeIndex, dice, index_tree, matching_regions
from .cf_skeleton import skeleton, skeleton_similarity
from .gst import Tile, greedy_string_tiling, gst_features, match_lines, token_span_to_lines
from .score import (
    FEATURES,
    StructuralProfile,
    build_profile,
    build_profiles,
    score_candidates,
    score_pair,
)

__all__ = [
    "FEATURES",
    "StructuralProfile",
    "SubtreeIndex",
    "Tile",
    "build_profile",
    "build_profiles",
    "dice",
    "greedy_string_tiling",
    "gst_features",
    "index_tree",
    "match_lines",
    "matching_regions",
    "score_candidates",
    "score_pair",
    "skeleton",
    "skeleton_similarity",
    "token_span_to_lines",
]
