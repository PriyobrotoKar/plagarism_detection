"""T10: equivalent expressions (clone Type 4).

  * `i++` / `++i` / `i--` used as a statement or loop update  ->  `i += 1` / `i -= 1`
  * `x op= e`  <->  `x = x op (e)`              (identifier targets only)
  * `a < b`    ->  `b > a`   (both operands free of calls and side effects, so order cannot matter)
  * `!(a < b)` ->  `a >= b`  and Python `not a == b` -> `a != b`
"""

from __future__ import annotations

import random

import tree_sitter as ts

from codeplag.types import Language

from ..base import Edit, Source, apply_edits, contains, non_overlapping, sample_sites

_FLIP = {"<": ">", ">": "<", "<=": ">=", ">=": "<=", "==": "==", "!=": "!="}
_NEGATE = {"<": ">=", ">=": "<", ">": "<=", "<=": ">", "==": "!=", "!=": "=="}
_ARITH = {"+", "-", "*", "/", "%", "//", "&", "|", "^", "<<", ">>"}
_IMPURE = ("call", "call_expression", "method_invocation", "object_creation_expression", "update_expression",
           "assignment_expression", "assignment", "augmented_assignment", "await", "yield", "named_expression")


def _op(node: ts.Node, src: Source) -> str | None:
    ops = [c for c in node.children if not c.is_named]
    return src.t(ops[0]) if len(ops) == 1 else None


def _updates(src: Source) -> list[Edit]:
    edits = []
    for n in src.find("update_expression"):
        p = n.parent
        statement_like = p is not None and (
            p.type == "expression_statement" or (p.type == "for_statement" and n in p.children_by_field_name("update"))
        )
        arg = n.child_by_field_name("argument") or next((c for c in n.named_children), None)
        op = _op(n, src)
        if not statement_like or arg is None or op not in ("++", "--") or contains(src, arg, *_IMPURE):
            continue
        edits.append(Edit(n.start_byte, n.end_byte, f"{src.t(arg)} {op[0]}= 1"))
    return edits


def _compound(src: Source) -> list[Edit]:
    edits = []
    for n in src.find("assignment_expression", "augmented_assignment", "assignment"):
        left, right = n.child_by_field_name("left"), n.child_by_field_name("right")
        op = next((src.t(c) for c in n.children if not c.is_named), None)
        if left is None or right is None or op is None or left.type != "identifier":
            continue
        if op.endswith("=") and op[:-1] in _ARITH:
            edits.append(Edit(n.start_byte, n.end_byte, f"{src.t(left)} = {src.t(left)} {op[:-1]} ({src.t(right)})"))
        elif op == "=" and right.type in ("binary_expression", "binary_operator"):
            inner_left = right.child_by_field_name("left")
            inner_op = _op(right, src)
            if (inner_left is not None and inner_left.type == "identifier" and src.t(inner_left) == src.t(left)
                    and inner_op in {"+", "-", "*", "/", "%", "//"}):
                rhs = right.child_by_field_name("right")
                edits.append(Edit(n.start_byte, n.end_byte, f"{src.t(left)} {inner_op}= {src.t(rhs)}"))
    return edits


def _comparisons(src: Source) -> list[Edit]:
    edits = []
    for n in src.find("binary_expression", "comparison_operator"):
        op = _op(n, src)
        operands = n.named_children
        if op not in _FLIP or len(operands) != 2 or any(contains(src, o, *_IMPURE) for o in operands):
            continue
        a, b = operands
        edits.append(Edit(n.start_byte, n.end_byte, f"{src.t(b)} {_FLIP[op]} {src.t(a)}"))
    return edits


def _negations(src: Source) -> list[Edit]:
    edits = []
    for n in src.find("unary_expression", "not_operator"):
        if n.type == "unary_expression" and _op(n, src) != "!":
            continue
        arg = n.child_by_field_name("argument") or (n.named_children[0] if n.named_children else None)
        while arg is not None and arg.type == "parenthesized_expression" and arg.named_child_count == 1:
            arg = arg.named_children[0]
        if arg is None or arg.type not in ("binary_expression", "comparison_operator") or len(arg.named_children) != 2:
            continue
        op = _op(arg, src)
        if op not in _NEGATE:
            continue
        a, b = arg.named_children
        edits.append(Edit(n.start_byte, n.end_byte, f"({src.t(a)} {_NEGATE[op]} {src.t(b)})"))
    return edits


def t10_expressions(src: Source, rng: random.Random) -> str | None:
    sites = _negations(src) + _updates(src) + _compound(src) + _comparisons(src)
    picked: list[Edit] = []
    for e in sample_sites(sites, rng, 0.5):
        if not any(e.start < p.end and p.start < e.end for p in picked):
            picked.append(e)
    return apply_edits(src, picked) if picked else None
