"""Instructor-template removal (report §Preprocessing, step 4).

The template is normalised exactly like a submission. Every token of a submission that lies inside a
k-gram of abstract tokens also present in the template is removed, so starter code handed out by the
instructor never counts as evidence of copying.

This uses *all* template k-grams rather than only winnowed fingerprints, which removes at least as much
template code as the fingerprint-based variant described in the report. The AST-subtree part of template
removal is applied in Stage 2 (``codeplag.structural``), which receives the template's parse trees.
"""

from __future__ import annotations

from codeplag.types import NormalisedSubmission


def template_kgrams(template: NormalisedSubmission, k: int) -> set[tuple[str, ...]]:
    kinds = template.kinds
    return {tuple(kinds[i : i + k]) for i in range(len(kinds) - k + 1)}


def remove_template(norm: NormalisedSubmission, kgrams: set[tuple[str, ...]], k: int) -> NormalisedSubmission:
    """Drop template-covered tokens in place; record the removed fraction (a fusion feature)."""
    original = len(norm.tokens)
    if not kgrams or original < k:
        return norm
    kinds = norm.kinds
    covered = bytearray(original)
    for i in range(original - k + 1):
        if tuple(kinds[i : i + k]) in kgrams:
            covered[i : i + k] = b"\x01" * k
    norm.tokens = [t for t, c in zip(norm.tokens, covered) if not c]
    norm.template_fraction_removed = sum(covered) / original
    return norm
