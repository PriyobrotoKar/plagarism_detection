"""T8: replace loop constructs; T9: replace conditional constructs (clone Type 4)."""

from __future__ import annotations

import random

import tree_sitter as ts

from codeplag.types import Language

from ..base import Edit, NameFactory, Source, apply_edits, contains, non_overlapping, sample_sites

_BLOCKS = ("compound_statement", "block")


def _inner(text: str) -> str:
    """Strip one pair of enclosing parentheses."""
    text = text.strip()
    return text[1:-1].strip() if text.startswith("(") and text.endswith(")") else text


def _braced(src: Source, node: ts.Node) -> str:
    return src.t(node) if node.type in _BLOCKS else "{ " + src.t(node) + " }"


# ------------------------------------------------------------------------------------------------ T8
def _c_for_to_while(src: Source, loop: ts.Node) -> Edit | None:
    body = loop.child_by_field_name("body")
    if body is None or contains(src, body, "continue_statement") or (loop.parent and loop.parent.type == "labeled_statement"):
        return None
    init_field = "init" if src.language is Language.JAVA else "initializer"
    inits = loop.children_by_field_name(init_field)
    cond = loop.child_by_field_name("condition")
    updates = loop.children_by_field_name("update")
    truth = "true" if src.language in (Language.JAVA, Language.CPP) else "1"
    indent = src.line_indent(loop)
    init_stmts = " ".join(src.t(i) if src.t(i).rstrip().endswith(";") else src.t(i) + ";" for i in inits)
    update_stmts = " ".join(src.t(u) + ";" for u in updates)
    cond_text = src.t(cond) if cond is not None else truth
    if body.type in _BLOCKS:
        inner = src.t(body)[:-1].rstrip()
        new_body = f"{inner}\n{indent}    {update_stmts}\n{indent}}}" if update_stmts else src.t(body)
    else:
        new_body = f"{{\n{indent}    {src.t(body)}\n{indent}    {update_stmts}\n{indent}}}"
    loop_text = f"while ({cond_text}) {new_body}"
    if not init_stmts:
        return Edit(loop.start_byte, loop.end_byte, loop_text)
    declares = any(i.type in ("declaration", "local_variable_declaration") for i in inits)
    if declares:
        return Edit(loop.start_byte, loop.end_byte, f"{{\n{indent}    {init_stmts}\n{indent}    {loop_text}\n{indent}}}")
    return Edit(loop.start_byte, loop.end_byte, f"{init_stmts}\n{indent}{loop_text}")


def _c_while_to_for(src: Source, loop: ts.Node) -> Edit | None:
    cond, body = loop.child_by_field_name("condition"), loop.child_by_field_name("body")
    if cond is None or body is None or contains(src, cond, "declaration", "init_declarator"):
        return None
    return Edit(loop.start_byte, loop.end_byte, f"for (; {_inner(src.t(cond))}; ) {src.t(body)}")


def _python_for_to_while(src: Source, loop: ts.Node, names: NameFactory) -> list[Edit] | None:
    left, right, body = (loop.child_by_field_name(k) for k in ("left", "right", "body"))
    if left is None or right is None or body is None or left.type != "identifier":
        return None
    if loop.child_by_field_name("alternative") is not None or body.start_point[0] == loop.start_point[0]:
        return None
    if right.type != "call" or src.t(right.child_by_field_name("function")) != "range":
        return None
    args = right.child_by_field_name("arguments")
    arg_nodes = [a for a in args.named_children] if args is not None else []
    if not 1 <= len(arg_nodes) <= 2 or any(a.type == "keyword_argument" or a.type.endswith("splat") for a in arg_nodes):
        return None
    if contains(src, body, "continue_statement", "function_definition", "lambda", "class_definition"):
        return None
    var = src.t(left)
    for a in src.find("assignment", "augmented_assignment", "for_statement", "for_in_clause", within=body):
        target = a.child_by_field_name("left")
        if target is not None and var in {src.t(i) for i in src.find("identifier", within=target)}:
            return None
    scope = loop.parent
    while scope is not None and scope.type not in ("function_definition", "module"):
        scope = scope.parent
    if scope is not None and any(src.t(i) == var and i.start_byte >= loop.end_byte for i in src.find("identifier", within=scope)):
        return None  # loop variable used after the loop: its final value would differ
    start, stop = ("0", src.t(arg_nodes[0])) if len(arg_nodes) == 1 else (src.t(arg_nodes[0]), src.t(arg_nodes[1]))
    end = names.fresh(hint="end")
    indent, body_indent = src.line_indent(loop), src.line_indent(body)
    colon = src.data.rfind(b":", loop.start_byte, body.start_byte)
    header = f"{var} = {start}\n{indent}{end} = {stop}\n{indent}while {var} < {end}:"
    return [Edit(loop.start_byte, colon + 1, header), Edit(body.end_byte, body.end_byte, f"\n{body_indent}{var} += 1")]


def t8_loops(src: Source, rng: random.Random) -> str | None:
    edits: list[Edit] = []
    if src.language is Language.PYTHON:
        names = NameFactory(src, rng)
        for loop in sample_sites(non_overlapping(src.find("for_statement")), rng, 0.6):
            new = _python_for_to_while(src, loop, names)
            if new:
                edits += new
    else:
        loops = non_overlapping(src.find("for_statement", "while_statement"))
        for loop in sample_sites(loops, rng, 0.6):
            edit = _c_for_to_while(src, loop) if loop.type == "for_statement" else _c_while_to_for(src, loop)
            if edit is not None:
                edits.append(edit)
    return apply_edits(src, edits) if edits else None


# ------------------------------------------------------------------------------------------------ T9
def _alternative(src: Source, node: ts.Node) -> ts.Node | None:
    """The statement in the else branch (unwrapping C's else_clause)."""
    alt = node.child_by_field_name("alternative")
    if alt is not None and alt.type == "else_clause":
        alt = alt.named_children[-1] if alt.named_children else None
    return alt


def _single_assignment(src: Source, stmt: ts.Node | None) -> tuple[str, str] | None:
    """(target, value) if `stmt` is exactly one `x = value;` (possibly inside braces)."""
    if stmt is None:
        return None
    if stmt.type in _BLOCKS:
        inner = [c for c in stmt.named_children if c.type not in src.adapter.comment_types]
        if len(inner) != 1:
            return None
        stmt = inner[0]
    if stmt.type != "expression_statement" or stmt.named_child_count != 1:
        return None
    expr = stmt.named_children[0]
    if expr.type not in ("assignment_expression", "assignment"):
        return None
    op = next((c for c in expr.children if not c.is_named), None)
    left, right = expr.child_by_field_name("left"), expr.child_by_field_name("right")
    if op is None or src.t(op) != "=" or left is None or right is None or left.type != "identifier":
        return None
    return src.t(left), src.t(right)


def _c_negate_swap(src: Source, node: ts.Node) -> Edit | None:
    cons, alt = node.child_by_field_name("consequence"), _alternative(src, node)
    cond = node.child_by_field_name("condition")
    if cons is None or alt is None or cond is None or alt.type == "if_statement":
        return None
    if ";" in _inner(src.t(cond)) or contains(src, cond, "declaration", "init_declarator"):
        return None
    return Edit(node.start_byte, node.end_byte,
                f"if (!({_inner(src.t(cond))})) {_braced(src, alt)} else {_braced(src, cons)}")


def _c_ternary(src: Source, node: ts.Node) -> Edit | None:
    cons, alt, cond = node.child_by_field_name("consequence"), _alternative(src, node), node.child_by_field_name("condition")
    if cond is None or alt is None or alt.type == "if_statement":
        return None
    a, b = _single_assignment(src, cons), _single_assignment(src, alt)
    if not a or not b or a[0] != b[0]:
        return None
    return Edit(node.start_byte, node.end_byte, f"{a[0]} = ({_inner(src.t(cond))}) ? ({a[1]}) : ({b[1]});")


_CASE_LITERALS = ("number_literal", "char_literal", "decimal_integer_literal", "character_literal")


def _c_switch(src: Source, node: ts.Node) -> Edit | None:
    if node.parent is not None and node.parent.type == "else_clause":
        return None  # only start at the head of a chain
    if node.parent is not None and node.parent.type == "if_statement" and _alternative(src, node.parent) == node:
        return None
    branches: list[tuple[str, ts.Node | None]] = []
    var: str | None = None
    cur: ts.Node | None = node
    while cur is not None and cur.type == "if_statement":
        cond = cur.child_by_field_name("condition")
        expr = cond.named_children[0] if cond is not None and cond.named_child_count == 1 else None
        if expr is None or expr.type != "binary_expression" or src.t(expr.child_by_field_name("operator") or expr.children[1]) != "==":
            return None
        left, right = expr.child_by_field_name("left"), expr.child_by_field_name("right")
        if left is None or right is None:
            return None
        if left.type == "identifier" and right.type in _CASE_LITERALS:
            v, k = src.t(left), src.t(right)
        elif right.type == "identifier" and left.type in _CASE_LITERALS:
            v, k = src.t(right), src.t(left)
        else:
            return None
        if var is None:
            var = v
        if v != var:
            return None
        branches.append((k, cur.child_by_field_name("consequence")))
        cur = _alternative(src, cur)
    default = cur
    keys = [k for k, _ in branches]
    if len(branches) < 2 or len(set(keys)) != len(keys):
        return None
    bodies = [b for _, b in branches] + ([default] if default is not None else [])
    if any(b is None or contains(src, b, "break_statement", "continue_statement") for b in bodies):
        return None
    indent = src.line_indent(node)
    lines = [f"switch ({var}) {{"]
    for k, body in branches:
        assert body is not None  # checked above
        lines.append(f"{indent}    case {k}: {_braced(src, body)} break;")
    if default is not None:
        lines.append(f"{indent}    default: {_braced(src, default)} break;")
    lines.append(f"{indent}}}")
    return Edit(node.start_byte, node.end_byte, "\n".join(lines))


def _python_simple_else(node: ts.Node) -> tuple[ts.Node, ts.Node] | None:
    alts = node.children_by_field_name("alternative")
    if len(alts) != 1 or alts[0].type != "else_clause":
        return None
    cons, else_body = node.child_by_field_name("consequence"), alts[0].child_by_field_name("body")
    if cons is None or else_body is None:
        return None
    if cons.start_point[0] == node.start_point[0] or else_body.start_point[0] == alts[0].start_point[0]:
        return None  # inline blocks
    return cons, else_body


def _python_negate_swap(src: Source, node: ts.Node) -> list[Edit] | None:
    pair = _python_simple_else(node)
    cond = node.child_by_field_name("condition")
    if pair is None or cond is None:
        return None
    cons, else_body = pair
    return [
        Edit(cond.start_byte, cond.end_byte, f"not ({src.t(cond)})"),
        Edit(cons.start_byte, cons.end_byte, src.t(else_body)),
        Edit(else_body.start_byte, else_body.end_byte, src.t(cons)),
    ]


def _python_ternary(src: Source, node: ts.Node) -> list[Edit] | None:
    pair = _python_simple_else(node)
    cond = node.child_by_field_name("condition")
    if pair is None or cond is None:
        return None
    a, b = (_single_assignment(src, blk) for blk in pair)
    if not a or not b or a[0] != b[0]:
        return None
    return [Edit(node.start_byte, node.end_byte, f"{a[0]} = ({a[1]}) if ({src.t(cond)}) else ({b[1]})")]


def t9_conditionals(src: Source, rng: random.Random) -> str | None:
    ifs = src.find("if_statement")
    options = [_python_ternary, _python_negate_swap] if src.language is Language.PYTHON else [_c_switch, _c_ternary, _c_negate_swap]
    edits: list[Edit] = []
    order = rng.sample(ifs, len(ifs))
    for rate in (0.6, 1.0):  # second pass only if the random pass found nothing
        for node in order:
            if any(node.start_byte < e.end and e.start < node.end_byte for e in edits) or rng.random() > rate:
                continue
            for make in options:
                new = make(src, node)
                if new:
                    edits += new if isinstance(new, list) else [new]
                    break
        if edits:
            break
    return apply_edits(src, edits) if edits else None
