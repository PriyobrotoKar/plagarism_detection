"""AST chunking for the encoder (report §Stage 3).

A submission becomes function-level chunks; whatever lies outside functions (globals, imports, a
Python script body) becomes one more chunk if it has any content. Comments are removed (they are free
to change under plagiarism). A function longer than the encoder's limit is split at statement
boundaries into windows that overlap by about `overlap` tokens; each window repeats the signature.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

import tree_sitter as ts

from codeplag.obfuscate.base import SPECS, Source
from codeplag.types import Language

_EXTRA_FUNCTIONS = {Language.JAVA: {"constructor_declaration"}}
_BLANK_LINES = re.compile(r"\n\s*\n+")


@dataclass(frozen=True, slots=True)
class Chunk:
    file_index: int
    name: str
    start_line: int  # 1-based, inclusive
    end_line: int
    text: str


def approx_tokens(text: str) -> int:
    """Cheap stand-in for a sub-word tokenizer (BPE yields roughly one token per 3.5 characters of code)."""
    return max(1, len(text) // 3)


_BOILERPLATE_LINE = re.compile(r"^\s*(#\s*include\b|import\b|from\s+\S+\s+import\b|package\b|using\s+namespace\b)")
_CLASS_SHELL = re.compile(r"\b(public|private|protected|static|final|abstract|class|interface|extends|implements)\b"
                          r"|[A-Za-z_]\w*(?=\s*(extends|implements|\{))|[{};]")


def _has_content(rest: str) -> bool:
    """False if what lies outside functions is only includes/imports and empty class shells."""
    lines = [l for l in rest.splitlines() if l.strip() and not _BOILERPLATE_LINE.match(l)]
    return bool(_CLASS_SHELL.sub("", "\n".join(lines)).strip())


def _function_nodes(src: Source) -> list[ts.Node]:
    types = SPECS[src.language].function_types | _EXTRA_FUNCTIONS.get(src.language, set())
    out = []
    for node in src.find(*types):
        parent, nested = node.parent, False
        while parent is not None:  # keep outermost functions; nested ones stay inside their parent
            if parent.type in types:
                nested = True
                break
            parent = parent.parent
        if not nested:
            out.append(node)
    return out


def _clean(src: Source, start: int, end: int, comments: list[ts.Node]) -> str:
    """Text of [start, end) with comments removed and blank lines collapsed."""
    parts, pos = [], start
    for c in comments:
        if c.end_byte <= start or c.start_byte >= end:
            continue
        parts.append(src.data[pos : max(pos, c.start_byte)])
        pos = max(pos, c.end_byte)
    parts.append(src.data[pos:end])
    text = b"".join(parts).decode("utf-8", errors="replace")
    return _BLANK_LINES.sub("\n", text).strip()


def _split(src: Source, fn: ts.Node, comments, name, file_index, count, max_tokens, overlap) -> list[Chunk]:
    body = fn.child_by_field_name("body")
    stmts = [c for c in (body.named_children if body is not None else []) if c.type not in src.adapter.comment_types]
    if body is None or len(stmts) < 2:
        text = _clean(src, fn.start_byte, fn.end_byte, comments)  # cannot split: the encoder truncates
        return [Chunk(file_index, name, fn.start_point[0] + 1, fn.end_point[0] + 1, text)]
    header = _clean(src, fn.start_byte, body.start_byte, comments)
    budget = max(32, max_tokens - count(header))
    sizes = [count(_clean(src, s.start_byte, s.end_byte, comments)) for s in stmts]
    chunks: list[Chunk] = []
    i = 0
    while i < len(stmts):
        j, used = i, 0
        while j < len(stmts) and (j == i or used + sizes[j] <= budget):
            used += sizes[j]
            j += 1
        text = header + "\n" + _clean(src, stmts[i].start_byte, stmts[j - 1].end_byte, comments)
        chunks.append(Chunk(file_index, f"{name}#{len(chunks) + 1}", stmts[i].start_point[0] + 1,
                            stmts[j - 1].end_point[0] + 1, text))
        if j >= len(stmts):
            break
        back, k = 0, j  # next window starts `overlap` tokens back, but always moves forward
        while k - 1 > i and back + sizes[k - 1] <= overlap:
            back += sizes[k - 1]
            k -= 1
        i = k
    return chunks


def chunk_source(text: str, language: Language | str, file_index: int = 0,
                 count_tokens: Callable[[str], int] = approx_tokens, max_tokens: int = 512,
                 overlap: int = 64) -> list[Chunk]:
    src = Source(text, Language(language))
    comments = sorted(src.find(*src.adapter.comment_types), key=lambda n: n.start_byte)
    chunks: list[Chunk] = []
    functions = sorted(_function_nodes(src), key=lambda n: n.start_byte)
    for fn in functions:
        name_node = fn.child_by_field_name("name")
        if name_node is None:  # C/C++: name sits inside the declarator
            decl = fn.child_by_field_name("declarator")
            while decl is not None and decl.child_by_field_name("declarator") is not None:
                decl = decl.child_by_field_name("declarator")
            name_node = decl
        name = src.t(name_node) if name_node is not None else "<function>"
        whole = _clean(src, fn.start_byte, fn.end_byte, comments)
        if count_tokens(whole) <= max_tokens:
            chunks.append(Chunk(file_index, name, fn.start_point[0] + 1, fn.end_point[0] + 1, whole))
        else:
            chunks += _split(src, fn, comments, name, file_index, count_tokens, max_tokens, overlap)
    # Everything outside functions (class shells excluded when they hold nothing but functions).
    pieces, pos = [], 0
    for fn in functions:
        pieces.append(_clean(src, pos, fn.start_byte, comments))
        pos = fn.end_byte
    pieces.append(_clean(src, pos, len(src.data), comments))
    rest = "\n".join(p for p in pieces if p)
    if _has_content(rest):
        lines = [n.start_point[0] + 1 for n in src.root.named_children] or [1]
        chunks.append(Chunk(file_index, "<module>", min(lines), src.root.end_point[0] + 1, rest))
    return chunks
