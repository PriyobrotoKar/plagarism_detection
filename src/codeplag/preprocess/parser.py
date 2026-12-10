"""Tree-sitter parser construction (one cached parser per language)."""

from __future__ import annotations

from functools import lru_cache
from importlib import import_module

import tree_sitter as ts

from codeplag.types import Language

_GRAMMAR_MODULES = {
    Language.C: "tree_sitter_c",
    Language.CPP: "tree_sitter_cpp",
    Language.JAVA: "tree_sitter_java",
    Language.PYTHON: "tree_sitter_python",
}


@lru_cache(maxsize=None)
def get_language(language: Language) -> ts.Language:
    module = import_module(_GRAMMAR_MODULES[language])
    return ts.Language(module.language())


@lru_cache(maxsize=None)
def get_parser(language: Language) -> ts.Parser:
    return ts.Parser(get_language(language))


def parse(text: str, language: Language) -> ts.Tree:
    """Parse source text. Tree-sitter is error tolerant: broken code yields ERROR/MISSING nodes."""
    return get_parser(language).parse(text.encode("utf-8"))
