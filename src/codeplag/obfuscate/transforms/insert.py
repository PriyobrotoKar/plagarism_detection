"""T6: insert dead or redundant code (clone Type 3).

Dead statements go after simple statements (declarations, assignments, calls), never after jumps,
so Java's unreachable-code rule is respected. Each uses a fresh name, so it can never clash.
"""

from __future__ import annotations

import random

from codeplag.types import Language

from ..base import Edit, NameFactory, Source, apply_edits, sample_sites

_AFTER = {
    Language.PYTHON: ("expression_statement",),
    Language.C: ("declaration", "expression_statement"),
    Language.CPP: ("declaration", "expression_statement"),
    Language.JAVA: ("local_variable_declaration", "expression_statement"),
}


def _dead(lang: Language, names: NameFactory, rng: random.Random, indent: str) -> str:
    name = names.fresh()
    k = rng.randrange(0, 100)
    if lang is Language.PYTHON:
        return rng.choice([
            f"{name} = {k}",
            f"if False:\n{indent}    {name} = {k}",
            f"{name} = [{k}] * 0",
            f"for {name} in range(0):\n{indent}    pass",
        ])
    if lang is Language.JAVA:
        return rng.choice([
            f"int {name} = {k};",
            f"if (false) {{\n{indent}    int {name} = {k};\n{indent}}}",
            f"boolean {name} = {k} < 0;",
            f"for (int {name} = 0; {name} < 0; {name}++) {{\n{indent}}}",
        ])
    zero = "false" if lang is Language.CPP else "0"
    return rng.choice([
        f"int {name} = {k};",
        f"if ({zero}) {{\n{indent}    int {name} = {k};\n{indent}    (void){name};\n{indent}}}",
        f"{{ int {name} = {k}; (void){name}; }}",
        f"for (int {name} = 0; {name} < 0; {name}++) {{\n{indent}}}",
    ])


def t6_dead_code(src: Source, rng: random.Random) -> str | None:
    sites = []
    for block in src.find("block", "compound_statement"):
        parent = block.parent
        if parent is not None and parent.type in ("switch_statement", "case_statement"):
            continue
        if block.start_point[0] == (parent.start_point[0] if parent is not None else -1) and src.language is Language.PYTHON:
            continue  # inline Python block such as `for v in xs: total += v`
        for stmt in block.named_children:
            if stmt.type in _AFTER[src.language] and src.t(stmt).strip():
                sites.append(stmt)
    names = NameFactory(src, rng)
    edits = []
    for stmt in sample_sites(sites, rng, 0.3):
        indent = src.line_indent(stmt)
        edits.append(Edit(stmt.end_byte, stmt.end_byte, "\n" + indent + _dead(src.language, names, rng, indent)))
    return apply_edits(src, edits) if edits else None
