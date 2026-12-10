"""Common adapter description: how one Tree-sitter grammar maps onto the abstract token vocabulary."""

from __future__ import annotations

from dataclasses import dataclass, field

# Abstract vocabulary entries (report §Preprocessing, "Token abstraction").
ID = "ID"
NUM = "NUM"
STR = "STR"


@dataclass(frozen=True)
class Adapter:
    language: str
    comment_types: frozenset[str]
    identifier_types: frozenset[str]
    number_types: frozenset[str]
    string_types: frozenset[str]
    # Node types whose whole text is one token (no descent), e.g. f-strings, raw strings.
    atomic_types: frozenset[str] = frozenset()
    # Well-known library names kept verbatim (not abstracted to ID) when used in a call/member context.
    library_names: frozenset[str] = frozenset()
    # Names kept verbatim wherever they appear (cout, endl, NULL, stdin, ...).
    always_keep: frozenset[str] = frozenset()
    # Parent node types in which a plain `identifier` counts as a library use.
    call_contexts: frozenset[str] = frozenset()
    # Non-`identifier` identifier-like types (type names, namespaces) kept if in library_names anywhere.
    library_type_contexts: frozenset[str] = field(default_factory=frozenset)

    @property
    def leaf_like(self) -> frozenset[str]:
        return self.comment_types | self.number_types | self.string_types | self.atomic_types
