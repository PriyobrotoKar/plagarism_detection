"""Shared data types passed between pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class Language(str, Enum):
    C = "c"
    CPP = "cpp"
    JAVA = "java"
    PYTHON = "python"


LANGUAGE_EXTENSIONS: dict[Language, frozenset[str]] = {
    Language.C: frozenset({".c", ".h"}),
    Language.CPP: frozenset({".cpp", ".cc", ".cxx", ".c++", ".hpp", ".hh", ".hxx", ".h"}),
    Language.JAVA: frozenset({".java"}),
    Language.PYTHON: frozenset({".py"}),
}

# Default language per extension (".h" defaults to C; pass lang="cpp" to treat it as C++).
EXTENSIONS: dict[str, Language] = {
    ".c": Language.C,
    ".h": Language.C,
    ".cpp": Language.CPP,
    ".cc": Language.CPP,
    ".cxx": Language.CPP,
    ".c++": Language.CPP,
    ".hh": Language.CPP,
    ".hxx": Language.CPP,
    ".hpp": Language.CPP,
    ".java": Language.JAVA,
    ".py": Language.PYTHON,
}


@dataclass(frozen=True, slots=True)
class SourceFile:
    path: Path
    text: str


@dataclass(slots=True)
class Submission:
    """One student's submission (possibly several files)."""

    id: str
    language: Language
    files: list[SourceFile]
    timestamp: float | None = None


@dataclass(frozen=True, slots=True)
class Token:
    """Abstract token with a pointer back to the original source location."""

    kind: str  # abstract vocabulary entry, e.g. "ID", "NUM", "STR", "for", "+=", "printf"
    text: str  # original text
    file_index: int
    line: int  # 1-based
    col: int  # 0-based


@dataclass(slots=True)
class NormalisedSubmission:
    submission: Submission
    tokens: list[Token]
    trees: list[Any] = field(default_factory=list)  # one Tree-sitter tree per file
    error_nodes: int = 0
    template_fraction_removed: float = 0.0
    trivial: bool = False

    @property
    def kinds(self) -> list[str]:
        return [t.kind for t in self.tokens]


@dataclass(frozen=True, slots=True)
class Match:
    """An aligned matching region between two submissions (for evidence reports)."""

    a_start: int  # token index
    b_start: int
    length: int
    source: str = "gst"  # gst | ast | semantic


@dataclass(frozen=True, slots=True)
class ChunkMatch:
    """Two semantically similar chunks (functions), by file and 1-based line range (for evidence)."""

    a_file: int
    a_lines: tuple[int, int]
    b_file: int
    b_lines: tuple[int, int]
    score: float
    a_name: str = ""
    b_name: str = ""


@dataclass(slots=True)
class PairScore:
    a: str
    b: str
    features: dict[str, float] = field(default_factory=dict)
    matches: list[Match] = field(default_factory=list)
    probability: float | None = None
    shap: dict[str, float] = field(default_factory=dict)
    chunk_matches: list[ChunkMatch] = field(default_factory=list)
