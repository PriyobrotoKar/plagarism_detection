"""Control-flow skeletons (report §AST Subtree Fingerprints, last paragraph).

The skeleton of a program is the pre-order sequence of its loop (L), branch (B), call (C) and return
(R) nodes. ``for`` and ``while`` both map to L, so the skeleton survives loop-construct replacement
(T8) and every expression-level change. Similarity is 1 - normalised edit distance.
"""

from __future__ import annotations

import tree_sitter as ts
from rapidfuzz.distance import Levenshtein

from codeplag.preprocess.adapters import Adapter


def skeleton(tree: ts.Tree, adapter: Adapter) -> str:
    symbols = adapter.cf_symbols
    out: list[str] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type in adapter.comment_types:
            continue
        sym = symbols.get(node.type)
        if sym:
            out.append(sym)
        stack.extend(reversed(node.children))
    return "".join(out)


def skeleton_similarity(a: str, b: str) -> float:
    if not a and not b:
        return 0.0
    return Levenshtein.normalized_similarity(a, b)
