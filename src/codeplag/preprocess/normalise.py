"""Comment/layout removal and token abstraction (report §Preprocessing, steps 1-3).

Every leaf of the Tree-sitter tree becomes one abstract token:
  identifiers -> ID, numeric literals -> NUM, string/char literals -> STR,
  keywords / operators / punctuation -> kept verbatim,
  well-known library calls (printf, System.out.println, len, ...) -> kept verbatim.
Comments (and Python docstrings) are dropped; whitespace never produces tokens.
Each token remembers its original file, line and column for the evidence reports.
"""

from __future__ import annotations

import tree_sitter as ts

from codeplag.types import Language, NormalisedSubmission, Submission, Token

from .adapters import ID, NUM, STR, Adapter, get_adapter
from .parser import parse


def _is_docstring(node: ts.Node) -> bool:
    parent = node.parent
    return parent is not None and parent.type == "expression_statement" and parent.named_child_count == 1


def _identifier_kind(node: ts.Node, text: str, adapter: Adapter) -> str:
    if text in adapter.always_keep:
        return text
    if text in adapter.library_names:
        if node.type in adapter.library_type_contexts:
            return text
        parent = node.parent
        if parent is not None and parent.type in adapter.call_contexts:
            return text
    return ID


def tokenize_tree(tree: ts.Tree, adapter: Adapter, file_index: int = 0) -> tuple[list[Token], int]:
    """Return (abstract tokens, number of ERROR/MISSING nodes) for one parsed file."""
    tokens: list[Token] = []
    errors = 0
    leaf_like = adapter.leaf_like
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        ntype = node.type
        if node.is_missing:
            errors += 1
            continue
        if ntype == "ERROR":
            errors += 1
        if ntype in adapter.comment_types:
            continue

        if ntype in leaf_like or node.child_count == 0:
            text = node.text.decode("utf-8", errors="replace") if node.text is not None else ""
            if ntype in adapter.string_types or ntype in adapter.atomic_types:
                if adapter.language == "python" and ntype == "string" and _is_docstring(node):
                    continue
                kind = STR
            elif ntype in adapter.number_types:
                kind = NUM
            elif ntype in adapter.identifier_types:
                kind = _identifier_kind(node, text, adapter)
            elif node.is_named:
                kind = text  # named leaves such as primitive_type "int", true, null, this
            else:
                kind = ntype  # anonymous node: keyword, operator or punctuation
            if not kind.strip():
                continue  # e.g. Python's zero-width indentation tokens
            row, col = node.start_point
            tokens.append(Token(kind=kind, text=text, file_index=file_index, line=row + 1, col=col))
            continue

        stack.extend(reversed(node.children))
    return tokens, errors


def normalise(submission: Submission, min_tokens: int = 0) -> NormalisedSubmission:
    """Parse and normalise every file of a submission (files are already in canonical order)."""
    adapter = get_adapter(submission.language)
    tokens: list[Token] = []
    trees = []
    errors = 0
    for index, source in enumerate(submission.files):
        tree = parse(source.text, submission.language)
        file_tokens, file_errors = tokenize_tree(tree, adapter, index)
        tokens.extend(file_tokens)
        trees.append(tree)
        errors += file_errors
    return NormalisedSubmission(
        submission=submission,
        tokens=tokens,
        trees=trees,
        error_nodes=errors,
        trivial=len(tokens) < min_tokens,
    )


def normalise_text(text: str, language: Language | str) -> list[str]:
    """Convenience helper: abstract token kinds of a single source string."""
    language = Language(language)
    tree = parse(text, language)
    tokens, _ = tokenize_tree(tree, get_adapter(language))
    return [t.kind for t in tokens]
