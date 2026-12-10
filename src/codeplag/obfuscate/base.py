"""Edit engine shared by all obfuscation transforms.

A transform never regenerates code. It parses the source with Tree-sitter, decides on a set of
non-overlapping byte-range replacements, and applies them to the original text, so everything it
does not touch stays byte-for-byte identical.
"""

from __future__ import annotations

import builtins
import keyword
import random
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

import tree_sitter as ts

from codeplag.preprocess.adapters import get_adapter
from codeplag.preprocess.parser import parse
from codeplag.types import Language


@dataclass(frozen=True)
class Edit:
    start: int  # byte offsets into the UTF-8 source
    end: int
    text: str


class Source:
    """A parsed program plus helpers for building edits."""

    def __init__(self, text: str, language: Language) -> None:
        self.text = text
        self.language = language
        self.data = text.encode("utf-8")
        self.tree = parse(text, language)
        self.root = self.tree.root_node
        self.adapter = get_adapter(language)

    def t(self, node: ts.Node | None) -> str:
        return "" if node is None else self.data[node.start_byte : node.end_byte].decode("utf-8")

    def slice(self, start: int, end: int) -> str:
        return self.data[start:end].decode("utf-8")

    def walk(self, node: ts.Node | None = None) -> Iterator[ts.Node]:
        stack = [node or self.root]
        while stack:
            n = stack.pop()
            yield n
            stack.extend(reversed(n.children))

    def find(self, *types: str, within: ts.Node | None = None) -> list[ts.Node]:
        wanted = set(types)
        return [n for n in self.walk(within) if n.type in wanted]

    def line_indent(self, node: ts.Node) -> str:
        """Leading whitespace of the line on which `node` starts."""
        line_start = self.data.rfind(b"\n", 0, node.start_byte) + 1
        m = re.match(rb"[ \t]*", self.data[line_start:])
        return m.group(0).decode() if m else ""

    def identifiers(self) -> set[str]:
        kinds = self.adapter.identifier_types
        return {self.t(n) for n in self.walk() if n.type in kinds}

    def has_errors(self) -> bool:
        return self.root.has_error


def apply_edits(src: Source, edits: list[Edit]) -> str:
    """Apply non-overlapping edits (later ones first). Overlapping edits raise ValueError."""
    ordered = sorted(edits, key=lambda e: (e.start, e.end))
    for prev, cur in zip(ordered, ordered[1:]):
        if cur.start < prev.end:
            raise ValueError(f"overlapping edits {prev} and {cur}")
    data = src.data
    for e in reversed(ordered):
        data = data[: e.start] + e.text.encode("utf-8") + data[e.end :]
    return data.decode("utf-8")


def non_overlapping(nodes: list[ts.Node]) -> list[ts.Node]:
    """Keep the outermost nodes in source order, dropping any that overlap an earlier pick."""
    picked: list[ts.Node] = []
    for n in sorted(nodes, key=lambda n: (n.start_byte, -n.end_byte)):
        if not picked or n.start_byte >= picked[-1].end_byte:
            picked.append(n)
    return picked


def sample_sites(sites: list, rng: random.Random, rate: float = 0.6) -> list:
    """Random subset of sites, never empty when sites exist."""
    if not sites:
        return []
    chosen = [s for s in sites if rng.random() < rate]
    return chosen or [rng.choice(sites)]


def contains(src: Source, node: ts.Node, *types: str) -> bool:
    return any(n.type in types for n in src.walk(node))


# ---------------------------------------------------------------------------------------------
# Per-language facts used by several transforms
# ---------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class LangSpec:
    block_types: frozenset[str]
    function_types: frozenset[str]
    call_types: frozenset[str]
    line_comment: str
    keywords: frozenset[str]
    reserved: frozenset[str] = field(default_factory=frozenset)  # names that must never be produced
    c_family: bool = True


_C_KEYWORDS = frozenset(
    """auto break case char const continue default do double else enum extern float for goto if inline
    int long register restrict return short signed sizeof static struct switch typedef union unsigned
    void volatile while bool true false main printf scanf""".split()
)
_CPP_KEYWORDS = _C_KEYWORDS | frozenset(
    """alignas alignof and asm catch class constexpr const_cast decltype delete dynamic_cast explicit
    export friend mutable namespace new noexcept not nullptr operator or private protected public
    reinterpret_cast static_assert static_cast template this thread_local throw try typeid typename
    using virtual wchar_t xor std cin cout endl string vector""".split()
)
_JAVA_KEYWORDS = frozenset(
    """abstract assert boolean break byte case catch char class const continue default do double else
    enum extends final finally float for goto if implements import instanceof int interface long native
    new package private protected public return short static strictfp super switch synchronized this
    throw throws transient try void volatile while var record yield true false null main String System
    Math Scanner Integer""".split()
)

SPECS: dict[Language, LangSpec] = {
    Language.PYTHON: LangSpec(
        block_types=frozenset({"block"}),
        function_types=frozenset({"function_definition"}),
        call_types=frozenset({"call"}),
        line_comment="#",
        keywords=frozenset(keyword.kwlist) | frozenset(dir(builtins)) | {"self", "cls"},
        c_family=False,
    ),
    Language.C: LangSpec(
        block_types=frozenset({"compound_statement"}),
        function_types=frozenset({"function_definition"}),
        call_types=frozenset({"call_expression"}),
        line_comment="//",
        keywords=_C_KEYWORDS,
    ),
    Language.CPP: LangSpec(
        block_types=frozenset({"compound_statement"}),
        function_types=frozenset({"function_definition"}),
        call_types=frozenset({"call_expression"}),
        line_comment="//",
        keywords=_CPP_KEYWORDS,
    ),
    Language.JAVA: LangSpec(
        block_types=frozenset({"block"}),
        function_types=frozenset({"method_declaration"}),
        call_types=frozenset({"method_invocation", "object_creation_expression"}),
        line_comment="//",
        keywords=_JAVA_KEYWORDS,
    ),
}


# ---------------------------------------------------------------------------------------------
# Fresh, natural-looking identifiers
# ---------------------------------------------------------------------------------------------

_WORDS = """count total idx value temp result data arr num flag sum acc item val res cnt tmp buf
size len limit pos cur prev next left right low high mid key part step base width depth score best
worst first last start end order rank level mark seen found answer output input number list table
grid row col node edge cost weight dist""".split()


class NameFactory:
    """Generates identifiers that do not clash with anything in the program or the language."""

    def __init__(self, src: Source, rng: random.Random) -> None:
        self.rng = rng
        self.taken = src.identifiers() | set(SPECS[src.language].keywords) | set(src.adapter.library_names)
        self.taken |= set(src.adapter.always_keep)
        self.snake = src.language is Language.PYTHON or (src.language in (Language.C, Language.CPP) and rng.random() < 0.6)

    def fresh(self, hint: str | None = None, capital: bool = False) -> str:
        for attempt in range(1000):
            words = [hint] if hint and attempt < 5 else []
            words += self.rng.sample(_WORDS, 1 if words else self.rng.choice([1, 2, 2]))
            if attempt >= 20:
                words.append(str(self.rng.randrange(2, 99)))
            name = "_".join(words) if self.snake else words[0] + "".join(w.capitalize() for w in words[1:])
            if capital:
                name = "".join(w.capitalize() for w in name.split("_")) if "_" in name else name[:1].upper() + name[1:]
            if name not in self.taken and not keyword.iskeyword(name):
                self.taken.add(name)
                return name
        raise RuntimeError("could not generate a fresh identifier")


@dataclass(frozen=True)
class Transform:
    id: str
    name: str
    clone_type: int
    languages: frozenset[Language]
    fn: Callable[[Source, random.Random], str | None]

    def apply(self, text: str, language: Language, rng: random.Random) -> str | None:
        """Return the transformed program, or None if the transform has no site in this program."""
        if language not in self.languages:
            return None
        src = Source(text, language)
        out = self.fn(src, rng)
        return None if out is None or out == text else out


ALL_LANGUAGES = frozenset(Language)
