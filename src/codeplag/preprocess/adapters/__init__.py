"""Per-language adapters mapping grammar node types to the abstract token vocabulary."""

from codeplag.types import Language

from . import c, cpp, java, python
from .base import ID, NUM, STR, Adapter

_ADAPTERS: dict[Language, Adapter] = {
    Language.C: c.ADAPTER,
    Language.CPP: cpp.ADAPTER,
    Language.JAVA: java.ADAPTER,
    Language.PYTHON: python.ADAPTER,
}


def get_adapter(language: Language) -> Adapter:
    return _ADAPTERS[language]


__all__ = ["ID", "NUM", "STR", "Adapter", "get_adapter"]
