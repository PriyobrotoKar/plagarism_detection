"""Loaders for the public benchmarks (report §Public Benchmarks). Each reads the dataset as distributed
(a directory or the original archive) and returns uniform `Program` / `Pair` records.

Download with `scripts/download_datasets.py`; nothing here touches the network.
"""

from __future__ import annotations

import json
import re
import tarfile
import zipfile
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from .records import CLONE, NON_CLONE, PLAGIARISED, Pair, Program

# IR-Plag README: non-plagiarised submissions 13 and 15 are alike in these tasks; one is excluded.
IRPLAG_SUSPECT = {"case-02", "case-03", "case-04", "case-06", "case-07"}


def iter_files(path: str | Path) -> Iterator[tuple[PurePosixPath, bytes]]:
    """(relative path, bytes) of every file in a directory, .zip or .tar(.gz) archive, in sorted order."""
    path = Path(path)
    if path.is_dir():
        for f in sorted(path.rglob("*")):
            if f.is_file():
                yield PurePosixPath(f.relative_to(path).as_posix()), f.read_bytes()
    elif zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            for info in sorted(zf.infolist(), key=lambda i: i.filename):
                rel = PurePosixPath(info.filename)
                if not info.is_dir() and not rel.is_absolute() and ".." not in rel.parts:
                    yield rel, zf.read(info)
    elif tarfile.is_tarfile(path):
        # Read in stream order: random access into a compressed tar re-decompresses from the start.
        items = []
        with tarfile.open(path, "r|*") as tf:
            for member in tf:
                rel = PurePosixPath(member.name)
                if member.isfile() and not rel.is_absolute() and ".." not in rel.parts:
                    fh = tf.extractfile(member)
                    if fh is not None:
                        items.append((rel, fh.read()))
        yield from sorted(items, key=lambda item: str(item[0]))
    else:
        raise FileNotFoundError(path)


def _text(data: bytes) -> str:
    try:
        return data.decode("utf-8").removeprefix("﻿")
    except UnicodeDecodeError:
        return data.decode("latin-1")


# --------------------------------------------------------------------------------------------- IR-Plag
def load_irplag(path: str | Path, exclude_suspect: bool = True) -> tuple[list[Program], list[Pair]]:
    """IR-Plag (Karnalim et al. 2019): 7 Java tasks; per task an original, independent solutions and
    plagiarised copies at levels L1-L6. Files of one submission folder are concatenated."""
    groups: dict[tuple, list[tuple[PurePosixPath, bytes]]] = {}
    for rel, data in iter_files(path):
        if rel.suffix.lower() != ".java":
            continue
        parts = [p.lower() for p in rel.parts]
        case_idx = next((i for i, p in enumerate(parts) if re.fullmatch(r"case-?\d+", p)), None)
        if case_idx is None or len(parts) < case_idx + 3:
            continue  # need at least case/<kind>/<file>
        case = parts[case_idx]
        kind = parts[case_idx + 1]
        rest = parts[case_idx + 2 : -1]
        if kind == "original":
            key = (case, "original", "")
        elif kind == "non-plagiarized" and rest:
            key = (case, "non-plagiarized", rest[0])
        elif kind == "plagiarized" and len(rest) >= 2:
            key = (case, "plagiarized", f"{rest[0].upper()}/{rest[1]}")
        else:
            continue
        groups.setdefault(key, []).append((rel, data))

    programs, pairs = [], []
    originals: dict[str, str] = {}
    for (case, kind, _sub), files in sorted(groups.items()):
        source = "\n".join(_text(d) for _, d in sorted(files))
        if kind == "original":
            pid = f"irplag/{case}/original"
            originals[case] = pid
            programs.append(Program(pid, f"irplag/{case}", "java", source, "irplag", author="original"))
    for (case, kind, sub), files in sorted(groups.items()):
        if kind == "original" or case not in originals:
            continue
        if exclude_suspect and kind == "non-plagiarized" and case in IRPLAG_SUSPECT and sub == "15":
            continue
        source = "\n".join(_text(d) for _, d in sorted(files))
        pid = f"irplag/{case}/{kind}/{sub}"
        if kind == "plagiarized":
            level = sub.split("/")[0]
            programs.append(Program(pid, f"irplag/{case}", "java", source, "irplag",
                                    family_id=originals[case], meta={"level": level}))
            pairs.append(Pair(originals[case], pid, 1, PLAGIARISED, f"irplag/{case}", f"irplag/{case}", level=level))
        else:
            programs.append(Program(pid, f"irplag/{case}", "java", source, "irplag", author=sub))
    return programs, pairs


# --------------------------------------------------------------------------------------------- POJ-104
_CPP_HINTS = re.compile(r"#\s*include\s*<(iostream|cstdio|cstring|cmath|algorithm|string|vector)>|\bcout\b|\bcin\b|using\s+namespace")


# This release of POJ-104 has its #include lines stripped. Sources are kept as distributed; this
# prelude is prepended only when compiling them for behaviour verification.
POJ104_PRELUDE = {
    "c": "#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <math.h>\n#include <ctype.h>\n",
    "cpp": "#include <iostream>\n#include <iomanip>\n#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n"
           "#include <cmath>\n#include <cctype>\n#include <string>\n#include <algorithm>\n#include <vector>\n"
           "using namespace std;\n",
}


def _c_or_cpp(source: str) -> str:
    """C++ if it uses C++ I/O or namespaces, or parses as C++ but not as C; otherwise C."""
    if _CPP_HINTS.search(source):
        return "cpp"
    from codeplag.obfuscate.base import Source
    from codeplag.types import Language

    if Source(source, Language.C).has_errors() and not Source(source, Language.CPP).has_errors():
        return "cpp"
    return "c"


def load_poj104(path: str | Path) -> list[Program]:
    """POJ-104 (Mou et al. 2016): ProgramData/<problem 1..104>/<n>.txt, independent C/C++ solutions."""
    programs = []
    for rel, data in iter_files(path):
        parts = rel.parts
        if len(parts) < 2 or not parts[-2].isdigit() or rel.suffix not in (".txt", ".c", ".cpp"):
            continue
        source = data.decode("latin-1")
        problem = parts[-2]
        lang = _c_or_cpp(source)
        programs.append(Program(f"poj104/{problem}/{rel.stem}", f"poj104/{problem}", lang, source, "poj104",
                                author=f"poj104/{problem}/{rel.stem}"))
    return programs


# ----------------------------------------------------------------------------------------- BigCloneBench
def load_bigclonebench(path: str | Path) -> tuple[list[Program], list[Pair]]:
    """BigCloneBench in CodeXGLUE form: data.jsonl ({"idx", "func"}) and train/valid/test.txt
    (idx1 idx2 label). Official splits are kept; the functions carry no problem ids."""
    files = {rel.name: data for rel, data in iter_files(path) if rel.name in ("data.jsonl", "train.txt", "valid.txt", "test.txt")}
    if "data.jsonl" not in files:
        raise FileNotFoundError("data.jsonl not found")
    programs = {}
    for line in files["data.jsonl"].decode("utf-8").splitlines():
        if line.strip():
            js = json.loads(line)
            pid = f"bcb/{js['idx']}"
            programs[pid] = Program(pid, pid, "java", js["func"], "bigclonebench")
    pairs = []
    for name, split in (("train.txt", "train"), ("valid.txt", "val"), ("test.txt", "test")):
        for line in files.get(name, b"").decode("utf-8").splitlines():
            cols = line.split()
            if len(cols) != 3:
                continue
            a, b, label = f"bcb/{cols[0]}", f"bcb/{cols[1]}", int(cols[2])
            if a in programs and b in programs:
                pairs.append(Pair(a, b, label, CLONE if label else NON_CLONE, a, b, split=split))
    return list(programs.values()), pairs


# ----------------------------------------------------------------------------------------------- SOCO
def load_soco(path: str | Path) -> tuple[list[Program], list[Pair]]:
    """SOCO (FIRE 2014). Distributed on request by the task organisers, in a layout we have not seen;
    implement once a copy is available."""
    raise NotImplementedError("SOCO is not publicly downloadable; see data/README.md")
