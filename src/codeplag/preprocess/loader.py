"""Load a cohort of submissions from a directory or a ZIP archive.

Accepted layouts (report §User Interface, "New analysis"):
  * flat:              root/alice.py, root/bob.py            -> one submission per file
  * folder-per-student root/alice/main.c, root/alice/util.c -> one submission per top-level folder
A single wrapping folder (e.g. ``hw1.zip -> hw1/...``) is unwrapped automatically. ZIPs are read in
memory and never extracted to disk.
"""

from __future__ import annotations

import zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

from codeplag.types import EXTENSIONS, LANGUAGE_EXTENSIONS, Language, SourceFile, Submission

MAX_FILE_BYTES = 1_000_000
_IGNORED_DIRS = {"__MACOSX", "__pycache__", ".git", ".idea", ".vscode", "node_modules", "venv", ".venv"}


def decode(data: bytes) -> str:
    text = data.decode("utf-8", errors="replace")
    return text.removeprefix("﻿")


def _is_ignored(parts: tuple[str, ...]) -> bool:
    return any(p.startswith(".") or p in _IGNORED_DIRS for p in parts)


def _accepts(suffix: str, lang: Language | None) -> bool:
    suffix = suffix.lower()
    if lang is None:
        return suffix in EXTENSIONS
    return suffix in LANGUAGE_EXTENSIONS[lang]


def _read_entries(path: Path) -> list[tuple[PurePosixPath, bytes]]:
    """Return (relative posix path, content) for every regular file under `path` (dir or zip)."""
    entries: list[tuple[PurePosixPath, bytes]] = []
    if path.is_dir():
        for f in sorted(path.rglob("*")):
            if f.is_file() and f.stat().st_size <= MAX_FILE_BYTES:
                rel = PurePosixPath(f.relative_to(path).as_posix())
                entries.append((rel, f.read_bytes()))
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            for info in sorted(zf.infolist(), key=lambda i: i.filename):
                if info.is_dir() or info.file_size > MAX_FILE_BYTES:
                    continue
                rel = PurePosixPath(info.filename)
                if rel.is_absolute() or ".." in rel.parts:
                    continue
                entries.append((rel, zf.read(info)))
    elif path.is_file():
        entries.append((PurePosixPath(path.name), path.read_bytes()))
    else:
        raise FileNotFoundError(path)
    return entries


def detect_language(files: list[SourceFile]) -> Language:
    counts = Counter(EXTENSIONS[f.path.suffix.lower()] for f in files if f.path.suffix.lower() in EXTENSIONS)
    if not counts:
        raise ValueError("no recognised source files")
    # C++ wins over C when both appear (C++ projects often contain .h files).
    if counts.get(Language.CPP) and counts.get(Language.C):
        return Language.CPP
    return counts.most_common(1)[0][0]


def load_submissions(path: str | Path, lang: Language | str | None = None) -> list[Submission]:
    """Load every submission under `path`, sorted by id. Files are ordered canonically (sorted)."""
    path = Path(path)
    language = Language(lang) if lang is not None else None

    entries = [
        (rel, data)
        for rel, data in _read_entries(path)
        if not _is_ignored(rel.parts) and _accepts(rel.suffix, language)
    ]
    # Unwrap a single common top-level folder.
    while entries and all(len(rel.parts) > 1 for rel, _ in entries) and len({rel.parts[0] for rel, _ in entries}) == 1:
        entries = [(PurePosixPath(*rel.parts[1:]), data) for rel, data in entries]

    groups: dict[str, list[SourceFile]] = defaultdict(list)
    for rel, data in entries:
        sid = rel.parts[0] if len(rel.parts) > 1 else rel.stem
        inner = PurePosixPath(*rel.parts[1:]) if len(rel.parts) > 1 else rel
        groups[sid].append(SourceFile(path=Path(inner), text=decode(data)))

    submissions = []
    for sid in sorted(groups):
        files = sorted(groups[sid], key=lambda f: f.path.as_posix())
        submissions.append(Submission(id=sid, language=language or detect_language(files), files=files))
    return submissions


def load_template(path: str | Path, lang: Language | str | None = None) -> Submission:
    """Load instructor template code (a file, directory or ZIP) as a single pseudo-submission."""
    path = Path(path)
    language = Language(lang) if lang is not None else None
    files = [
        SourceFile(path=Path(rel), text=decode(data))
        for rel, data in _read_entries(path)
        if not _is_ignored(rel.parts) and _accepts(rel.suffix, language)
    ]
    if not files:
        raise ValueError(f"no template source files found in {path}")
    return Submission(id="__template__", language=language or detect_language(files), files=files)
