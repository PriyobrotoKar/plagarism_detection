"""T3: change literals and types (clone Type 2), always value-preserving.

  * decimal integer literals -> hexadecimal (`10` -> `0xa`), suffixes kept
  * decimal floating literals -> scientific notation with the same decimal value (`0.5` -> `5e-1`), so
    they parse to exactly the same double
  * C / C++ / Java character literals -> escapes (`'A'` -> `'\\x41'` in C, `'\\u0041'` in Java)
  * Python: swap the quote style of strings that contain no quotes or escapes
  * C / C++: `int` -> `long` for local scalar variables that never reach printf/scanf-style calls or `&`

Changing output messages (mentioned in the report) is deliberately not done: it changes behaviour.
Java `int` -> `long` is not done either: the narrowing rules make it fail to compile almost everywhere.
"""

from __future__ import annotations

import random
import re
from decimal import Decimal, InvalidOperation

from codeplag.types import Language

from ..base import Edit, Source, apply_edits, sample_sites

_INT = {
    Language.PYTHON: re.compile(r"^(0|[1-9][0-9]*)$"),
    Language.C: re.compile(r"^(0|[1-9][0-9]*)([uUlL]*)$"),
    Language.CPP: re.compile(r"^(0|[1-9][0-9]*)([uUlL]*)$"),
    Language.JAVA: re.compile(r"^(0|[1-9][0-9]*)([lL]?)$"),
}
_FLOAT = re.compile(r"^((?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)([fFdDlL]?)$")
_FMT_CALLS = {"printf", "scanf", "fprintf", "fscanf", "sprintf", "sscanf", "snprintf"}


def _numbers(src: Source) -> list[Edit]:
    edits = []
    for n in src.find(*src.adapter.number_types):
        text = src.t(n)
        m = _INT[src.language].match(text)
        if m:
            value = int(m.group(1))
            suffix = m.group(2) if m.lastindex and m.lastindex >= 2 else ""
            edits.append(Edit(n.start_byte, n.end_byte, hex(value) + (suffix or "")))
            continue
        m = _FLOAT.match(text)
        if m and not (src.language is Language.PYTHON and m.group(2)):
            try:
                sign, digits, exp = Decimal(m.group(1)).as_tuple()
            except InvalidOperation:
                continue
            mantissa = "".join(map(str, digits)).lstrip("0") or "0"
            new = f"{mantissa}e{exp}{m.group(2)}"
            if new != text:
                edits.append(Edit(n.start_byte, n.end_byte, new))
    return edits


def _chars(src: Source) -> list[Edit]:
    edits = []
    for n in src.find("char_literal", "character_literal"):
        text = src.t(n)
        if len(text) == 3 and text[0] == text[2] == "'" and text[1].isalnum():
            code = ord(text[1])
            new = f"'\\u{code:04x}'" if src.language is Language.JAVA else f"'\\x{code:02x}'"
            edits.append(Edit(n.start_byte, n.end_byte, new))
    return edits


def _quotes(src: Source) -> list[Edit]:
    edits = []
    for n in src.find("string"):
        text = src.t(n)
        m = re.match(r"^([a-zA-Z]{0,2})(['\"])(.*)\2$", text, re.S)
        if not m or "\\" in m.group(3) or "'" in m.group(3) or '"' in m.group(3) or "\n" in m.group(3):
            continue
        if "{" in m.group(3) and "f" in m.group(1).lower():
            continue
        q = "'" if m.group(2) == '"' else '"'
        edits.append(Edit(n.start_byte, n.end_byte, f"{m.group(1)}{q}{m.group(3)}{q}"))
    return edits


def _widen_ints(src: Source) -> list[Edit]:
    """C/C++ `int` -> `long` on local scalar declarations whose names never reach varargs or `&`."""
    unsafe: set[str] = set()
    for call in src.find("call_expression"):
        fn = call.child_by_field_name("function")
        if fn is not None and src.t(fn) in _FMT_CALLS:
            unsafe |= {src.t(i) for i in src.find("identifier", within=call.child_by_field_name("arguments"))}
    for u in src.find("pointer_expression"):
        unsafe |= {src.t(i) for i in src.find("identifier", within=u)}
    edits = []
    for decl in src.find("declaration"):
        if decl.parent is None or decl.parent.type != "compound_statement":
            continue
        type_node = decl.child_by_field_name("type")
        if type_node is None or src.t(type_node) != "int":
            continue
        names: list[str] | None = []
        for d in decl.children_by_field_name("declarator"):
            ident = d if d.type == "identifier" else (d.child_by_field_name("declarator") if d.type == "init_declarator" else None)
            if ident is None or ident.type != "identifier":
                names = None
                break
            assert names is not None
            names.append(src.t(ident))
        if names and not (set(names) & unsafe):
            edits.append(Edit(type_node.start_byte, type_node.end_byte, "long"))
    return edits


def t3_literals(src: Source, rng: random.Random) -> str | None:
    sites = _numbers(src)
    if src.language is Language.PYTHON:
        sites += _quotes(src)
    else:
        sites += _chars(src)
    if src.language in (Language.C, Language.CPP):
        sites += _widen_ints(src)
    chosen = sample_sites(sites, rng, 0.5)
    return apply_edits(src, chosen) if chosen else None
