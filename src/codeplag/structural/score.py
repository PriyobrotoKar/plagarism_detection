"""Per-submission structural profiles and candidate-pair scoring.

Profiles are built once per submission (token ids, subtree multiset, control-flow skeleton); pair
scoring is then cheap. Template subtrees are excluded from every profile (report §Preprocessing step 4).
"""

from __future__ import annotations

from dataclasses import dataclass

from codeplag.config import StructuralConfig
from codeplag.lexical.hashing import token_id
from codeplag.preprocess import Cohort
from codeplag.preprocess.adapters import get_adapter
from codeplag.types import NormalisedSubmission, PairScore

from .ast_hash import SubtreeIndex, dice, index_tree
from .cf_skeleton import skeleton, skeleton_similarity
from .gst import Tile, greedy_string_tiling, gst_features, tiles_to_matches

FEATURES = (
    "struct_gst",
    "struct_gst_longest_tile",
    "struct_gst_tiles",
    "struct_ast_dice",
    "struct_cf_similarity",
)


@dataclass
class StructuralProfile:
    ids: list[int]
    subtrees: SubtreeIndex
    skeleton: str


def subtree_index(norm: NormalisedSubmission, config: StructuralConfig) -> SubtreeIndex:
    adapter = get_adapter(norm.submission.language)
    index = SubtreeIndex()
    for i, tree in enumerate(norm.trees):
        index_tree(tree, adapter, config.ast_min_height, i, into=index)
    return index


def build_profile(
    norm: NormalisedSubmission, config: StructuralConfig, template_hashes: set[bytes] | None = None
) -> StructuralProfile:
    adapter = get_adapter(norm.submission.language)
    subtrees = subtree_index(norm, config)
    if template_hashes:
        subtrees.discard(template_hashes)
    return StructuralProfile(
        ids=[token_id(t.kind) for t in norm.tokens],
        subtrees=subtrees,
        skeleton="".join(skeleton(tree, adapter) for tree in norm.trees),
    )


def build_profiles(cohort: Cohort, config: StructuralConfig | None = None) -> dict[str, StructuralProfile]:
    config = config or StructuralConfig()
    template_hashes = set(subtree_index(cohort.template, config).counts) if cohort.template else None
    return {s.submission.id: build_profile(s, config, template_hashes) for s in cohort.comparable}


def score_pair(
    a: StructuralProfile, b: StructuralProfile, config: StructuralConfig | None = None
) -> tuple[dict[str, float], list[Tile]]:
    config = config or StructuralConfig()
    tiles = greedy_string_tiling(a.ids, b.ids, config.gst_min_match, config.gst_initial_search)
    features = gst_features(tiles, len(a.ids), len(b.ids))
    features["struct_ast_dice"] = dice(a.subtrees.counts, b.subtrees.counts)
    features["struct_cf_similarity"] = skeleton_similarity(a.skeleton, b.skeleton)
    return features, tiles


def score_candidates(
    cohort: Cohort,
    candidates: list[PairScore],
    config: StructuralConfig | None = None,
    profiles: dict[str, StructuralProfile] | None = None,
) -> list[PairScore]:
    """Add structural features and GST tiles (as matches) to every candidate pair, in place."""
    config = config or StructuralConfig()
    profiles = profiles if profiles is not None else build_profiles(cohort, config)
    for pair in candidates:
        features, tiles = score_pair(profiles[pair.a], profiles[pair.b], config)
        pair.features.update(features)
        pair.matches = [m for m in pair.matches if m.source != "gst"] + tiles_to_matches(tiles)
    return candidates
