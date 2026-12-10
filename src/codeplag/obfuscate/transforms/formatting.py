"""T1: reformat and change comments (clone Type 1).

Sub-operations, a random non-empty subset of which is applied (re-parsing between them):
  * remove some comments, and add generic comments before some statements
  * change spacing between tokens on the same line
  * change the indentation unit (all languages; Python block structure is preserved by scaling)
  * C-family: toggle brace style (K&R <-> Allman); Python: add / remove blank lines
"""

from __future__ import annotations

import random
import re

from codeplag.types import Language

from ..base import Edit, Source, apply_edits

_COMMENTS = [
    "compute the result", "main logic", "helper", "loop over the values", "check the condition",
    "update the running total", "read input", "handle edge case", "store the answer", "temporary value",
    "iterate", "print the output", "initialise", "TODO: clean up", "done",
]
_NO_GLUE = set("()[]{},;:")
_ATOMIC = ("string", "string_literal", "char_literal", "character_literal", "raw_string_literal",
           "text_block", "system_lib_string", "concatenated_string")


def _leaves(src: Source):
    """Leaves in source order; strings, comments and preprocessor directives are atomic."""
    stack = [src.root]
    out = []
    while stack:
        n = stack.pop()
        if n.type.startswith("preproc") or n.type in _ATOMIC or n.type in src.adapter.comment_types or n.child_count == 0:
            out.append(n)
            continue
        stack.extend(reversed(n.children))
    return out


def _multiline_spans(src: Source) -> list[tuple[int, int]]:
    return [(n.start_byte, n.end_byte) for n in _leaves(src) if n.start_point[0] != n.end_point[0]]


def _inside(pos: int, spans: list[tuple[int, int]]) -> bool:
    return any(a < pos < b for a, b in spans)


def _own_line(src: Source, node) -> bool:
    line_start = src.data.rfind(b"\n", 0, node.start_byte) + 1
    return not src.data[line_start : node.start_byte].strip()


def _comments(src: Source, rng: random.Random) -> str:
    edits: list[Edit] = []
    for c in src.find(*src.adapter.comment_types):
        if rng.random() < 0.7:
            if _own_line(src, c):
                start = src.data.rfind(b"\n", 0, c.start_byte) + 1
                end = src.data.find(b"\n", c.end_byte)
                end = len(src.data) if end < 0 else end + 1
                edits.append(Edit(start, end, ""))
            else:
                start = c.start_byte
                while start > 0 and src.data[start - 1 : start] in (b" ", b"\t"):
                    start -= 1
                edits.append(Edit(start, c.end_byte, ""))
    taken = [(e.start, e.end) for e in edits]
    marker = "#" if src.language is Language.PYTHON else "//"
    blocks = src.find("block", "compound_statement")
    for block in blocks:
        for stmt in block.named_children:
            if stmt.type in src.adapter.comment_types or not _own_line(src, stmt) or rng.random() > 0.25:
                continue
            line_start = src.data.rfind(b"\n", 0, stmt.start_byte) + 1
            if any(a <= line_start < b for a, b in taken):
                continue
            text = f"{src.line_indent(stmt)}{marker} {rng.choice(_COMMENTS)}\n"
            edits.append(Edit(line_start, line_start, text))
            taken.append((line_start, line_start))
    return apply_edits(src, edits)


def _spacing(src: Source, rng: random.Random) -> str:
    leaves = _leaves(src)
    edits = []
    for prev, cur in zip(leaves, leaves[1:]):
        if prev.type.startswith("preproc") or cur.type.startswith("preproc") or "@" in (src.t(prev), src.t(cur)):
            continue
        if prev.type in src.adapter.comment_types:
            continue
        gap = src.data[prev.end_byte : cur.start_byte]
        if b"\n" in gap or gap.strip() or rng.random() > 0.3:
            continue
        a, b = src.t(prev), src.t(cur)
        if gap == b"":
            edits.append(Edit(prev.end_byte, cur.start_byte, " "))
        elif a[-1:] in _NO_GLUE or b[:1] in _NO_GLUE:
            if not (a[-1:].isalnum() and b[:1].isalnum()):
                edits.append(Edit(prev.end_byte, cur.start_byte, ""))
    return apply_edits(src, edits)


def _indent(src: Source, rng: random.Random) -> str:
    lines = src.data.split(b"\n")
    if src.language is Language.PYTHON and any(l[:1] == b"\t" for l in lines):
        return src.text
    widths = [len(l) - len(l.lstrip(b" ")) for l in lines if l.strip()]
    unit = min((w for w in widths if w > 0), default=4)
    choices = [u for u in (2, 3, 4, 8) if u != unit]
    new_unit = rng.choice(choices)
    spans = _multiline_spans(src)
    out, pos = [], 0
    for line in lines:
        lead = len(line) - len(line.lstrip(b" "))
        new_line = line
        if line.strip() and not _inside(pos, spans) and line[lead:lead + 1] != b"\t":
            new_line = b" " * ((lead // unit) * new_unit + lead % unit) + line[lead:]
        out.append(new_line)
        pos += len(line) + 1
    return b"\n".join(out).decode("utf-8")


def _braces(src: Source, rng: random.Random) -> str:
    edits = []
    leaves = _leaves(src)
    for prev, cur in zip(leaves, leaves[1:]):
        if src.t(cur) != "{" or cur.parent is None or cur.parent.type not in (
            "compound_statement", "block", "class_body", "field_declaration_list", "declaration_list"
        ):
            continue
        if prev.type in src.adapter.comment_types or prev.type.startswith("preproc") or rng.random() > 0.7:
            continue
        gap = src.data[prev.end_byte : cur.start_byte]
        if gap.strip():
            continue
        owner = cur.parent.parent or cur.parent
        if b"\n" in gap:
            edits.append(Edit(prev.end_byte, cur.start_byte, " "))
        else:
            edits.append(Edit(prev.end_byte, cur.start_byte, "\n" + src.line_indent(owner)))
    return apply_edits(src, edits)


def _blank_lines(src: Source, rng: random.Random) -> str:
    spans = _multiline_spans(src)
    lines = src.data.split(b"\n")
    out, pos = [], 0
    for line in lines:
        if not line.strip() and not _inside(pos, spans) and rng.random() < 0.6:
            pos += len(line) + 1
            continue
        out.append(line)
        if line.strip() and not _inside(pos, spans) and rng.random() < 0.1 and not line.rstrip().endswith(b"\\"):
            out.append(b"")
        pos += len(line) + 1
    return b"\n".join(out).decode("utf-8")


def t1_format(src: Source, rng: random.Random) -> str | None:
    ops = [_comments, _spacing, _indent, _braces if src.language is not Language.PYTHON else _blank_lines]
    chosen = [op for op in ops if rng.random() < 0.6] or [rng.choice(ops)]
    text = src.text
    for op in chosen:
        new = op(Source(text, src.language), rng)
        if not Source(new, src.language).has_errors() or src.has_errors():
            text = new
    return text
