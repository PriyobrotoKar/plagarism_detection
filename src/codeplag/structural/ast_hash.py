"""AST subtree fingerprints (Baxter et al. 1998; report §AST Subtree Fingerprints).

Every subtree is hashed bottom-up from node *types* only (never identifier names or literal values):

    hash(node) = H(type, [hash(child) for child in children])

with the children's hashes sorted for commutative operators (``a + b`` == ``b + a``) and kept in order
otherwise. A submission is the multiset M(s) of hashes of its subtrees of height >= h_min, and

    S_ast(a, b) = 2 |M(a) ∩ M(b)| / (|M(a)| + |M(b)|)       (multiset Dice)

Inserting dead code changes the hashes of the enclosing block and its ancestors only; every other
subtree is untouched, so S_ast degrades gracefully under insertion (T6).
"""

from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass, field

import tree_sitter as ts

from codeplag.preprocess.adapters import Adapter

COMMUTATIVE_OPERATORS = frozenset({"+", "*", "==", "!=", "&&", "||", "&", "|", "^", "and", "or"})


@dataclass(frozen=True)
class SubtreeLocation:
    file_index: int
    first_line: int  # 1-based
    last_line: int
    height: int


@dataclass
class SubtreeIndex:
    """Multiset of subtree hashes plus where each subtree occurs (for evidence highlighting)."""

    counts: Counter = field(default_factory=Counter)
    locations: dict[bytes, list[SubtreeLocation]] = field(default_factory=dict)

    def __len__(self) -> int:
        return sum(self.counts.values())

    def discard(self, hashes: set[bytes]) -> None:
        for h in hashes:
            self.counts.pop(h, None)
            self.locations.pop(h, None)


def _h(*parts: bytes) -> bytes:
    return hashlib.blake2b(b"\x00".join(parts), digest_size=8).digest()


def _is_commutative(node: ts.Node, adapter: Adapter) -> bool:
    if node.type not in adapter.binary_types:
        return False
    ops = [c.type for c in node.children if not c.is_named]
    return bool(ops) and all(op in COMMUTATIVE_OPERATORS for op in ops)


def _skip(node: ts.Node, adapter: Adapter) -> bool:
    if node.type in adapter.comment_types:
        return True
    if adapter.language == "python" and node.type == "expression_statement" and node.named_child_count == 1:
        return node.named_children[0].type == "string"  # docstring
    return False


def index_tree(tree: ts.Tree, adapter: Adapter, min_height: int, file_index: int = 0, into: SubtreeIndex | None = None) -> SubtreeIndex:
    """Hash every subtree of one parsed file (iterative post-order, safe for deep trees)."""
    out = into if into is not None else SubtreeIndex()
    results: dict[int, tuple[bytes, int]] = {}  # node id -> (hash, height)
    stack: list[tuple[ts.Node, bool]] = [(tree.root_node, False)]
    while stack:
        node, expanded = stack.pop()
        if _skip(node, adapter):
            continue
        if not expanded:
            stack.append((node, True))
            for child in node.children:
                stack.append((child, False))
            continue
        children = [results.pop(c.id) for c in node.children if c.id in results]
        child_hashes = [h for h, _ in children]
        if _is_commutative(node, adapter):
            child_hashes.sort()
        height = 1 + max((ht for _, ht in children), default=-1)
        h = _h(node.type.encode(), *child_hashes)
        results[node.id] = (h, height)
        if height >= min_height:
            out.counts[h] += 1
            out.locations.setdefault(h, []).append(
                SubtreeLocation(file_index, node.start_point[0] + 1, node.end_point[0] + 1, height)
            )
    return out


def dice(a: Counter, b: Counter) -> float:
    total = sum(a.values()) + sum(b.values())
    if total == 0:
        return 0.0
    common = sum(min(count, b[h]) for h, count in a.items() if h in b)
    return 2 * common / total


def matching_regions(a: SubtreeIndex, b: SubtreeIndex) -> list[tuple[SubtreeLocation, SubtreeLocation]]:
    """Maximal shared subtrees (a shared subtree inside a larger shared one is dropped), for reports."""
    pairs = []
    for h in a.counts.keys() & b.counts.keys():
        for la, lb in zip(sorted(a.locations[h], key=lambda l: (l.file_index, l.first_line)),
                          sorted(b.locations[h], key=lambda l: (l.file_index, l.first_line))):
            pairs.append((la, lb))
    pairs.sort(key=lambda p: -p[0].height)
    kept: list[tuple[SubtreeLocation, SubtreeLocation]] = []
    for la, lb in pairs:
        inside = any(
            ka.file_index == la.file_index and ka.first_line <= la.first_line and la.last_line <= ka.last_line
            for ka, _ in kept
        )
        if not inside:
            kept.append((la, lb))
    return sorted(kept, key=lambda p: (p[0].file_index, p[0].first_line))
