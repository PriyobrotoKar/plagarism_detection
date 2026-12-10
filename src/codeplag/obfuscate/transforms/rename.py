"""T2: rename identifiers consistently (clone Type 2).

Only names declared in the program are renamed; library names are never touched. Each name is
classified as a plain variable/parameter, a member (function, method, field, self-attribute) or a
type. Occurrences in member-access position (`obj.name`) are renamed only for members, so a local
variable called `count` does not break `lst.count(x)`.
"""

from __future__ import annotations

import random

import tree_sitter as ts

from codeplag.types import Language

from ..base import SPECS, Edit, NameFactory, Source, apply_edits

_JAVA_KEEP_METHODS = frozenset(
    "main toString equals hashCode compareTo compare run call iterator hasNext next close accept apply get test"
    .split()
)
VAR, MEMBER, TYPE = "var", "member", "type"


def _first_identifier(node: ts.Node | None, types=("identifier",)) -> ts.Node | None:
    if node is None:
        return None
    if node.type in types:
        return node
    for child in node.named_children:
        found = _first_identifier(child, types)
        if found is not None:
            return found
    return None


def _pattern_identifiers(node: ts.Node) -> list[ts.Node]:
    if node.type == "identifier":
        return [node]
    if node.type in ("pattern_list", "tuple_pattern", "list_pattern", "list_splat_pattern", "tuple", "list"):
        return [i for c in node.named_children for i in _pattern_identifiers(c)]
    return []


# ---------------------------------------------------------------------------------------------- Python
def _python_decls(src: Source) -> tuple[dict[str, set[str]], set[str]]:
    kinds: dict[str, set[str]] = {}
    params: set[str] = set()
    imported: set[str] = set()

    def add(node: ts.Node | None, kind: str) -> None:
        if node is not None and node.type == "identifier":
            kinds.setdefault(src.t(node), set()).add(kind)

    for n in src.walk():
        t = n.type
        if t in ("import_statement", "import_from_statement"):
            imported |= {src.t(i) for i in src.find("identifier", within=n)}
        elif t in ("function_definition", "class_definition"):
            add(n.child_by_field_name("name"), MEMBER)
        elif t == "parameters":
            for p in n.named_children:
                ident = p if p.type == "identifier" else (
                    p.child_by_field_name("name") if p.type in ("default_parameter", "typed_default_parameter")
                    else _first_identifier(p))
                if ident is not None:
                    add(ident, VAR)
                    params.add(src.t(ident))
        elif t in ("assignment", "augmented_assignment"):
            left = n.child_by_field_name("left")
            if left is None:
                continue
            if left.type == "attribute":
                obj = left.child_by_field_name("object")
                if obj is not None and src.t(obj) == "self":
                    add(left.child_by_field_name("attribute"), MEMBER)
            for ident in _pattern_identifiers(left):
                add(ident, VAR)
        elif t in ("for_statement", "for_in_clause"):
            left = n.child_by_field_name("left")
            for ident in _pattern_identifiers(left) if left is not None else []:
                add(ident, VAR)
        elif t == "named_expression":
            add(n.child_by_field_name("name"), VAR)
    for name in list(kinds):
        if name in imported or (name.startswith("__") and name.endswith("__")) or name in ("self", "cls"):
            del kinds[name]
    return kinds, params


def _python_occurrences(src: Source, kinds: dict[str, set[str]], params: set[str]):
    for n in src.find("identifier"):
        name = src.t(n)
        if name not in kinds:
            continue
        p = n.parent
        if p is not None and p.type in ("import_statement", "import_from_statement", "dotted_name", "aliased_import"):
            continue
        if p is not None and p.type == "attribute" and p.child_by_field_name("attribute") == n:
            if MEMBER in kinds[name]:
                yield n
            continue
        if p is not None and p.type == "keyword_argument" and p.child_by_field_name("name") == n:
            if name in params:
                yield n
            continue
        yield n


# ---------------------------------------------------------------------------------------------- Java
def _java_decls(src: Source) -> dict[str, set[str]]:
    kinds: dict[str, set[str]] = {}

    def add(node: ts.Node | None, kind: str) -> None:
        if node is not None:
            kinds.setdefault(src.t(node), set()).add(kind)

    for n in src.walk():
        t = n.type
        if t in ("class_declaration", "interface_declaration", "enum_declaration", "record_declaration"):
            add(n.child_by_field_name("name"), TYPE)
        elif t == "method_declaration":
            name = n.child_by_field_name("name")
            mods = next((c for c in n.children if c.type == "modifiers"), None)
            if name is not None and src.t(name) not in _JAVA_KEEP_METHODS and not (mods and "@" in src.t(mods)):
                add(name, MEMBER)
        elif t == "field_declaration":
            for d in n.children_by_field_name("declarator"):
                add(d.child_by_field_name("name"), MEMBER)
        elif t == "local_variable_declaration":
            for d in n.children_by_field_name("declarator"):
                add(d.child_by_field_name("name"), VAR)
        elif t in ("formal_parameter", "spread_parameter", "catch_formal_parameter", "enhanced_for_statement"):
            add(n.child_by_field_name("name") or _first_identifier(n), VAR)
    return kinds


def _java_occurrences(src: Source, kinds: dict[str, set[str]]):
    for n in src.find("identifier", "type_identifier"):
        name = src.t(n)
        if name not in kinds:
            continue
        if n.type == "type_identifier":
            if TYPE in kinds[name]:
                yield n
            continue
        p = n.parent
        if p is not None and p.type in ("import_declaration", "scoped_identifier", "package_declaration"):
            continue
        if p is not None and p.type == "field_access" and p.child_by_field_name("field") == n:
            if MEMBER in kinds[name]:
                yield n
            continue
        if p is not None and p.type == "method_invocation" and p.child_by_field_name("name") == n:
            if MEMBER in kinds[name]:
                yield n
            continue
        yield n


# ---------------------------------------------------------------------------------------------- C / C++
def _declarator_name(node: ts.Node | None) -> ts.Node | None:
    """The identifier at the bottom of a (pointer / array / init / reference / function) declarator."""
    while node is not None:
        if node.type in ("identifier", "field_identifier", "type_identifier"):
            return node
        if node.type in ("qualified_identifier", "destructor_name", "operator_name", "template_function"):
            return None
        inner = node.child_by_field_name("declarator")
        if inner is None:
            inner = next((c for c in node.named_children if c.type in (
                "identifier", "field_identifier", "pointer_declarator", "array_declarator", "reference_declarator",
                "function_declarator", "init_declarator", "parenthesized_declarator")), None)
        node = inner
    return None


def _c_decls(src: Source) -> dict[str, set[str]]:
    kinds: dict[str, set[str]] = {}

    def add(node: ts.Node | None, kind: str) -> None:
        if node is not None:
            kinds.setdefault(src.t(node), set()).add(kind)

    for n in src.walk():
        t = n.type
        if t in ("function_definition", "declaration", "field_declaration", "parameter_declaration",
                 "optional_parameter_declaration"):
            for d in n.children_by_field_name("declarator"):
                ident = _declarator_name(d)
                if ident is None:
                    continue
                kind = MEMBER if ident.type == "field_identifier" or t == "field_declaration" else VAR
                add(ident, kind)
        elif t in ("struct_specifier", "union_specifier", "enum_specifier", "class_specifier"):
            if n.child_by_field_name("body") is not None:
                add(n.child_by_field_name("name"), TYPE)
        elif t == "type_definition":
            for d in n.children_by_field_name("declarator"):
                add(_declarator_name(d), TYPE)
        elif t == "enumerator":
            add(n.child_by_field_name("name"), VAR)
        elif t == "for_range_loop":
            add(_declarator_name(n.child_by_field_name("declarator")), VAR)
    kinds.pop("main", None)
    return kinds


def _c_occurrences(src: Source, kinds: dict[str, set[str]]):
    for n in src.find("identifier", "type_identifier", "field_identifier"):
        name = src.t(n)
        if name not in kinds or any(a.type.startswith("preproc") for a in _ancestors(n)):
            continue
        if n.type == "type_identifier" and TYPE not in kinds[name]:
            continue
        if n.type == "field_identifier" and MEMBER not in kinds[name]:
            continue
        yield n


def _ancestors(node: ts.Node):
    p = node.parent
    while p is not None:
        yield p
        p = p.parent


# ---------------------------------------------------------------------------------------------- T2
def t2_rename(src: Source, rng: random.Random) -> str | None:
    lang = src.language
    params: set[str] = set()
    if lang is Language.PYTHON:
        kinds, params = _python_decls(src)
    elif lang is Language.JAVA:
        kinds = _java_decls(src)
    else:
        kinds = _c_decls(src)
    names = NameFactory(src, rng)
    reserved = SPECS[lang].keywords | src.adapter.library_names | src.adapter.always_keep
    candidates = sorted(n for n in kinds if n not in reserved)  # library names are never renamed
    chosen = [n for n in candidates if rng.random() < 0.7] or (candidates and [rng.choice(candidates)])
    if not chosen:
        return None
    mapping = {old: names.fresh(capital=TYPE in kinds[old]) for old in chosen}
    if lang is Language.PYTHON:
        occurrences = _python_occurrences(src, {k: v for k, v in kinds.items() if k in mapping}, params)
    elif lang is Language.JAVA:
        occurrences = _java_occurrences(src, {k: v for k, v in kinds.items() if k in mapping})
    else:
        occurrences = _c_occurrences(src, {k: v for k, v in kinds.items() if k in mapping})
    edits = {(n.start_byte, n.end_byte): Edit(n.start_byte, n.end_byte, mapping[src.t(n)]) for n in occurrences}
    return apply_edits(src, list(edits.values())) if edits else None

