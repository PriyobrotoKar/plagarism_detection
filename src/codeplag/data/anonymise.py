"""Anonymisation of departmental submissions (report §Departmental Dataset).

  * every submission gets a random identifier; the id -> student mapping is written only if asked for,
    to a separate file that must never leave the department
  * all comments are removed (they often carry names and roll numbers)
  * e-mail addresses, roll numbers and roster names are replaced in string literals and identifiers
  * file names containing personal data are replaced; Java public classes are renamed with their file
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field

from codeplag.obfuscate.base import Edit, Source, apply_edits
from codeplag.types import Language

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# Roll / registration numbers: long digit runs, or letters+digits codes such as 21CSE045, MAKAUT-123456.
ROLL = re.compile(r"\b(?:\d{6,}|[A-Za-z]{2,6}[-/]?\d{2,}[A-Za-z]*\d*)\b")


@dataclass
class Anonymiser:
    roster: list[str] = field(default_factory=list)  # student names, first and/or last names
    roll_pattern: re.Pattern = ROLL

    def __post_init__(self) -> None:
        words = sorted({w for name in self.roster for w in re.split(r"\W+", name) if len(w) >= 3}, key=len, reverse=True)
        self._names = re.compile(r"(?i)" + "|".join(map(re.escape, words))) if words else None

    def scrub_text(self, text: str, replacement: str = "REDACTED") -> str:
        text = EMAIL.sub(replacement, text)
        text = self.roll_pattern.sub(replacement, text)
        if self._names is not None:
            text = self._names.sub(replacement, text)
        return text

    def personal(self, text: str) -> bool:
        return self.scrub_text(text) != text

    def scrub_source(self, source: str, language: Language) -> str:
        src = Source(source, language)
        edits: list[Edit] = []
        for c in src.find(*src.adapter.comment_types):
            edits.append(Edit(c.start_byte, c.end_byte, ""))
        renamed: dict[str, str] = {}
        for n in src.walk():
            if n.type in src.adapter.string_types or n.type in src.adapter.atomic_types:
                text = src.t(n)
                new = self.scrub_text(text)
                if new != text:
                    edits.append(Edit(n.start_byte, n.end_byte, new))
            elif n.type in src.adapter.identifier_types:
                text = src.t(n)
                if self.personal(text):
                    new = renamed.setdefault(text, f"id{len(renamed) + 1}_{secrets.token_hex(2)}")
                    edits.append(Edit(n.start_byte, n.end_byte, new))
        # Python docstrings are strings and have been scrubbed; drop them entirely as they are comments.
        edits = _drop_overlaps(edits)
        return apply_edits(src, edits)


def _drop_overlaps(edits: list[Edit]) -> list[Edit]:
    out: list[Edit] = []
    for e in sorted(edits, key=lambda e: (e.start, -e.end)):
        if not out or e.start >= out[-1].end:
            out.append(e)
    return out


def random_id(prefix: str = "sub") -> str:
    return f"{prefix}_{secrets.token_hex(4)}"
