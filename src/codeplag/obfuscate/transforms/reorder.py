"""T4: reorder independent statements; T5: reorder functions / methods (clone Type 3)."""

from __future__ import annotations

import random

import tree_sitter as ts

from codeplag.types import Language

from ..base import Edit, Source, apply_edits, contains, sample_sites

# ------------------------------------------------------------------------------------------------ T4
_SIMPLE = {
    Language.PYTHON: ("expression_statement",),
    Language.C: ("declaration", "expression_statement"),
    Language.CPP: ("declaration", "expression_statement"),
    Language.JAVA: ("local_variable_declaration", "expression_statement"),
}
_SIDE_EFFECTS = ("call", "call_expression", "method_invocation", "object_creation_expression", "yield",
                 "await", "new_expression", "lambda", "lambda_expression")
_ASSIGN = ("assignment", "augmented_assignment", "assignment_expression")


def _reads_writes(src: Source, stmt: ts.Node) -> tuple[set[str], set[str]] | None:
    """(reads, writes) of a simple statement, or None if it is not a plain assignment/declaration."""
    if stmt.type not in _SIMPLE[src.language] or contains(src, stmt, *_SIDE_EFFECTS):
        return None
    writes: set[str] = set()
    written_nodes: set[int] = set()
    if stmt.type == "expression_statement":
        expr = stmt.named_children[0] if stmt.named_child_count == 1 else None
        if expr is None:
            return None
        if expr.type in _ASSIGN:
            left = expr.child_by_field_name("left")
            idents = src.find("identifier", within=left)
            if left is not None and left.type in ("identifier", "pattern_list", "tuple_pattern"):
                writes |= {src.t(i) for i in idents}
                written_nodes |= {i.id for i in idents}
            else:
                writes |= {src.t(i) for i in idents}  # a[i] = ...: base and index count as read and written
        elif expr.type == "update_expression":
            writes |= {src.t(i) for i in src.find("identifier", within=expr)}
        else:
            return None
    else:  # declarations
        for d in stmt.children_by_field_name("declarator"):
            name = d.child_by_field_name("name") or d.child_by_field_name("declarator") or d
            for i in src.find("identifier", within=name):
                writes.add(src.t(i))
                written_nodes.add(i.id)
                break
    reads = {src.t(i) for i in src.find("identifier", within=stmt) if i.id not in written_nodes}
    return reads, writes


def t4_reorder_statements(src: Source, rng: random.Random) -> str | None:
    pairs = []
    for block in src.find("block", "compound_statement", "module", "translation_unit"):
        stmts = [c for c in block.named_children if c.type not in src.adapter.comment_types]
        info = [_reads_writes(src, s) for s in stmts]
        i = 0
        while i < len(stmts) - 1:
            a, b = info[i], info[i + 1]
            if a and b and a[1] and b[1]:
                (ra, wa), (rb, wb) = a, b
                gap = src.data[stmts[i].end_byte : stmts[i + 1].start_byte]
                if not (wa & (rb | wb)) and not (wb & ra) and not gap.strip(b" \t\n;"):
                    pairs.append((stmts[i], stmts[i + 1]))
                    i += 2
                    continue
            i += 1
    chosen = sample_sites(pairs, rng, 0.7)
    edits = [
        Edit(a.start_byte, b.end_byte, src.t(b) + src.slice(a.end_byte, b.start_byte) + src.t(a)) for a, b in chosen
    ]
    return apply_edits(src, edits) if edits else None


# ------------------------------------------------------------------------------------------------ T5
def _derangement(items: list, rng: random.Random) -> list:
    if len(items) < 2:
        return items
    for _ in range(20):
        perm = items[:]
        rng.shuffle(perm)
        if perm != items:
            return perm
    return items[1:] + items[:1]


def _swap_slots(src: Source, slots: list[ts.Node], rng: random.Random) -> list[Edit]:
    perm = _derangement(slots, rng)
    return [Edit(s.start_byte, s.end_byte, src.t(p)) for s, p in zip(slots, perm) if s != p]


def _python_t5(src: Source, rng: random.Random) -> list[Edit]:
    containers = [src.root] + [n.child_by_field_name("body") for n in src.find("class_definition")]
    groups = []
    for body in containers:
        if body is None:
            continue
        slots = [c for c in body.named_children if c.type in ("function_definition", "decorated_definition", "class_definition")]
        if len(slots) >= 2:
            groups.append(slots)
    chosen = sample_sites(groups, rng, 0.8)
    # Nested containers (a class inside a reordered module) would overlap: keep the outermost only.
    edits: list[Edit] = []
    for slots in chosen:
        if not any(slots[0].start_byte >= e.start and slots[-1].end_byte <= e.end for e in edits):
            new = _swap_slots(src, slots, rng)
            if not any(n.start < e.end and e.start < n.end for n in new for e in edits):
                edits += new
    return edits


def _java_t5(src: Source, rng: random.Random) -> list[Edit]:
    edits = []
    top = [c for c in src.root.named_children if c.type in ("class_declaration", "interface_declaration", "enum_declaration")]
    if len(top) >= 2 and rng.random() < 0.5:
        edits += _swap_slots(src, top, rng)
    for body in src.find("class_body"):
        if any(body.start_byte >= e.start and body.end_byte <= e.end for e in edits):
            continue
        slots = [c for c in body.named_children if c.type in ("method_declaration", "constructor_declaration")]
        if len(slots) >= 2:
            edits += _swap_slots(src, slots, rng)
    return edits


def _c_function_item(node: ts.Node) -> ts.Node | None:
    if node.type == "function_definition":
        return node
    if node.type == "template_declaration":
        return next((c for c in node.named_children if c.type == "function_definition"), None)
    return None


def _c_t5(src: Source, rng: random.Random) -> list[Edit]:
    edits: list[Edit] = []
    items = [c for c in src.root.named_children if c.type not in src.adapter.comment_types]
    last_barrier = max((i for i, c in enumerate(items) if _c_function_item(c) is None), default=-1)
    movable = items[last_barrier + 1 :]
    if len(movable) >= 2 and not any(src.find("optional_parameter_declaration", within=m) for m in movable):
        protos = []
        for item in movable:
            fn = _c_function_item(item)
            assert fn is not None  # movable items were selected by _c_function_item
            body = fn.child_by_field_name("body")
            declarator = fn.child_by_field_name("declarator")
            if body is None or declarator is None or declarator.end_byte != max(
                c.end_byte for c in fn.children if c.end_byte <= body.start_byte
            ):
                return []  # K&R-style definitions: give up
            name = src.t(declarator.child_by_field_name("declarator")) if declarator.type == "function_declarator" else ""
            if name != "main":
                protos.append(src.slice(item.start_byte, body.start_byte).rstrip() + ";")
        indent = src.line_indent(movable[0])
        edits.append(Edit(movable[0].start_byte, movable[0].start_byte, ("\n" + indent).join(protos) + "\n\n" + indent))
        perm = _derangement(movable, rng)
        for slot, item in zip(movable, perm):
            if slot is item:
                continue
            if slot is movable[0]:
                # Merge with the prototype insertion at the same offset.
                proto = edits.pop(0)
                edits.insert(0, Edit(slot.start_byte, slot.end_byte, proto.text + src.t(item)))
            else:
                edits.append(Edit(slot.start_byte, slot.end_byte, src.t(item)))
    if src.language is Language.CPP:
        for body in src.find("field_declaration_list"):
            section: list[ts.Node] = []
            for child in body.named_children + [None]:
                if child is None or child.type == "access_specifier":
                    if len(section) >= 2:
                        edits += _swap_slots(src, section, rng)
                    section = []
                elif child.type == "function_definition":
                    section.append(child)
    return edits


def t5_reorder_functions(src: Source, rng: random.Random) -> str | None:
    if src.language is Language.PYTHON:
        edits = _python_t5(src, rng)
    elif src.language is Language.JAVA:
        edits = _java_t5(src, rng)
    else:
        edits = _c_t5(src, rng)
    return apply_edits(src, edits) if edits else None
