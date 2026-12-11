"""T7: split functions (clone Type 3).

A function's body is moved into a new helper with the same parameters, and the original function
becomes a one-line wrapper that calls it. This is the "extract into a helper" half of T7 in its
always-correct form; extracting arbitrary loop bodies (which needs data-flow analysis to find the
variables to pass and return) and inlining helpers are not implemented.
"""

from __future__ import annotations

import random

import tree_sitter as ts

from codeplag.types import Language

from ..base import Edit, NameFactory, Source, apply_edits, sample_sites
from .rename import _first_identifier


def _replace_name(src: Source, fn: ts.Node, name: ts.Node, header_end: int, new: str) -> str:
    return src.slice(fn.start_byte, name.start_byte) + new + src.slice(name.end_byte, header_end)


# ---------------------------------------------------------------------------------------------- Python
def _python_args(src: Source, params: ts.Node) -> list[str] | None:
    args, keyword_only = [], False
    for p in params.named_children:
        if p.type == "keyword_separator":
            keyword_only = True
            continue
        if p.type == "positional_separator":
            continue
        if p.type == "list_splat_pattern":
            args.append("*" + src.t(_first_identifier(p)))
            keyword_only = True
            continue
        if p.type == "dictionary_splat_pattern":
            args.append("**" + src.t(_first_identifier(p)))
            continue
        ident = p if p.type == "identifier" else (
            p.child_by_field_name("name") if p.type in ("default_parameter", "typed_default_parameter") else _first_identifier(p))
        if ident is None:
            return None
        name = src.t(ident)
        args.append(f"{name}={name}" if keyword_only else name)
    return args


def _python_split(src: Source, fn: ts.Node, names: NameFactory) -> Edit | None:
    if fn.parent is None or fn.parent.type not in ("module", "block") or src.t(fn).startswith("async"):
        return None
    if fn.parent.type == "block" and (fn.parent.parent is None or fn.parent.parent.type != "class_definition"):
        return None  # nested functions: closures make moving them risky
    body, name, params = (fn.child_by_field_name(k) for k in ("body", "name", "parameters"))
    if body is None or name is None or params is None or body.start_point[0] == fn.start_point[0]:
        return None
    args = _python_args(src, params)
    if args is None:
        return None
    callee_prefix = ""
    if fn.parent.type == "block":
        if not args or args[0] not in ("self", "cls"):
            return None  # static methods would need the class name
        callee_prefix, args = args[0] + ".", args[1:]
    colon = src.data.rfind(b":", fn.start_byte, body.start_byte)
    helper = names.fresh(hint=src.t(name).lstrip("_").split("_")[0] or None)
    header = src.slice(fn.start_byte, colon + 1)
    helper_header = _replace_name(src, fn, name, colon + 1, helper)
    rest = src.slice(colon + 1, fn.end_byte)
    di, bi = src.line_indent(fn), src.line_indent(body)
    text = f"{header}\n{bi}return {callee_prefix}{helper}({', '.join(args)})\n\n{di}{helper_header}{rest}"
    return Edit(fn.start_byte, fn.end_byte, text)


# ---------------------------------------------------------------------------------------------- Java
def _java_split(src: Source, fn: ts.Node, names: NameFactory) -> Edit | None:
    body, name, params = (fn.child_by_field_name(k) for k in ("body", "name", "parameters"))
    if body is None or name is None or params is None:
        return None
    args = []
    for p in params.named_children:
        if p.type in ("formal_parameter", "spread_parameter"):
            ident = p.child_by_field_name("name") or _first_identifier(p)
            if ident is None:
                return None
            args.append(src.t(ident))
        elif p.type == "receiver_parameter":
            return None
    returns = fn.child_by_field_name("type")
    helper = names.fresh(hint=src.t(name))
    header = src.slice(fn.start_byte, body.start_byte)
    # The helper must not inherit annotations such as @Override (it overrides nothing).
    annotations = [c for m in fn.children if m.type == "modifiers" for c in m.children
                   if c.type in ("annotation", "marker_annotation")]
    parts, pos = [], fn.start_byte
    for ann in annotations:
        parts.append(src.slice(pos, ann.start_byte))
        pos = ann.end_byte
        while src.data[pos : pos + 1] in (b" ", b"\t", b"\n", b"\r"):
            pos += 1
    parts.append(src.slice(pos, name.start_byte) + helper + src.slice(name.end_byte, body.start_byte))
    helper_header = "".join(parts)
    call = f"{helper}({', '.join(args)});"
    wrapper_body = "{ " + (call if returns is not None and src.t(returns) == "void" else "return " + call) + " }"
    indent = src.line_indent(fn)
    return Edit(fn.start_byte, fn.end_byte, f"{header}{wrapper_body}\n\n{indent}{helper_header}{src.t(body)}")


# ---------------------------------------------------------------------------------------------- C / C++
def _c_split(src: Source, fn: ts.Node, names: NameFactory) -> Edit | None:
    if fn.parent is None or fn.parent.type not in ("translation_unit", "field_declaration_list"):
        return None
    body, declarator = fn.child_by_field_name("body"), fn.child_by_field_name("declarator")
    if body is None or declarator is None or declarator.type != "function_declarator":
        return None  # pointer-returning or unusual declarators
    name = declarator.child_by_field_name("declarator")
    params = declarator.child_by_field_name("parameters")
    if name is None or name.type not in ("identifier", "field_identifier") or src.t(name) == "main" or params is None:
        return None
    args = []
    for p in params.named_children:
        if p.type == "variadic_parameter" or p.type == "optional_parameter_declaration":
            return None
        if p.type != "parameter_declaration":
            continue
        d = p.child_by_field_name("declarator")
        if d is None:
            if src.t(p).strip() == "void":
                continue
            return None
        ident = _first_identifier(d)
        if ident is None:
            return None
        args.append(src.t(ident))
    type_node = fn.child_by_field_name("type")
    is_void = type_node is not None and src.t(type_node) == "void"
    helper = names.fresh(hint=src.t(name))
    header = src.slice(fn.start_byte, body.start_byte)
    helper_header = _replace_name(src, fn, name, body.start_byte, helper)
    call = f"{helper}({', '.join(args)});"
    wrapper_body = "{ " + (call if is_void else "return " + call) + " }"
    indent = src.line_indent(fn)
    # The helper keeps the original body, which may call the original (recursion): at file level, declare
    # the wrapper first. (Inside a C++ class, members see each other and redeclaring one is an error.)
    prototype = ""
    if fn.parent.type == "translation_unit":
        prototype = src.slice(fn.start_byte, declarator.end_byte) + ";\n" + indent
    return Edit(fn.start_byte, fn.end_byte,
                f"{prototype}{helper_header}{src.t(body)}\n\n{indent}{header}{wrapper_body}")


def t7_split_functions(src: Source, rng: random.Random) -> str | None:
    names = NameFactory(src, rng)
    split = {Language.PYTHON: _python_split, Language.JAVA: _java_split}.get(src.language, _c_split)
    fn_type = "method_declaration" if src.language is Language.JAVA else "function_definition"
    candidates = [fn for fn in src.find(fn_type)]
    edits: list[Edit] = []
    for fn in sample_sites(candidates, rng, 0.4):
        edit = split(src, fn, names)
        if edit is not None and not any(edit.start < e.end and e.start < edit.end for e in edits):
            edits.append(edit)
    if not edits:  # sampled functions were unsuitable: try the others once
        for fn in candidates:
            edit = split(src, fn, names)
            if edit is not None:
                edits.append(edit)
                break
    return apply_edits(src, edits) if edits else None
