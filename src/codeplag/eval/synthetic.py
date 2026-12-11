"""Synthetic cohort for Stage 1 tests and benchmarks (a stand-in until the Stage 03 obfuscation toolkit).

Honest submissions: top-level modules of Python's standard library (independently written programs).
Plagiarised submissions: copies of some of them, disguised at the token level by
  * inserting a dead statement ``ID = NUM`` every few statements (T6, breaks token runs),
  * reordering top-level functions/classes (T5),
  * copying only part of the file into otherwise-original code (containment).
Identifier renaming, reformatting and comment changes (T1-T2) are already neutralised by Stage 01.
"""

from __future__ import annotations

import random
import sysconfig
from pathlib import Path

from codeplag.preprocess import Cohort, normalise
from codeplag.types import Language, NormalisedSubmission, SourceFile, Submission, Token

DEAD = ["ID", "=", "NUM"]
# Test suites, generated tables and demo code contain near-duplicate files, which are not "independent".
_EXCLUDED_DIRS = {"test", "tests", "encodings", "idlelib", "lib2to3", "turtledemo", "site-packages", "__pycache__", "__phello__"}


def stdlib_programs(count: int | None, seed: int = 0, min_tokens: int = 400, max_tokens: int = 6000) -> list[NormalisedSubmission]:
    lib = Path(sysconfig.get_paths()["stdlib"])
    files = sorted(
        p
        for p in lib.rglob("*.py")
        if not p.name.startswith("_") and not (set(p.relative_to(lib).parts[:-1]) & _EXCLUDED_DIRS)
    )
    out = []
    for path in files:
        sub = Submission(path.relative_to(lib).with_suffix("").as_posix().replace("/", "."), Language.PYTHON, [SourceFile(Path(path.name), path.read_text(errors="replace"))])
        norm = normalise(sub)
        if min_tokens <= len(norm.tokens) <= max_tokens:
            out.append(norm)
    random.Random(seed).shuffle(out)
    if count is None:
        return out
    if len(out) < count:
        raise RuntimeError(f"only {len(out)} stdlib modules available, need {count}")
    return out[:count]


def from_kinds(sid: str, kinds: list[str]) -> NormalisedSubmission:
    tokens = [Token(k, k, 0, 1, 0) for k in kinds]
    return NormalisedSubmission(Submission(sid, Language.PYTHON, []), tokens)


def insert_dead_code(kinds: list[str], every: int, rng: random.Random) -> list[str]:
    """Insert ``ID = NUM`` before roughly every `every`-th statement start."""
    out, since = [], 0
    for i, k in enumerate(kinds):
        if k in ("def", "if", "for", "while", "return") or (k == "ID" and i + 1 < len(kinds) and kinds[i + 1] == "="):
            since += 1
            if since >= every:
                out.extend(DEAD)
                since = rng.randrange(0, 2)
        out.append(k)
    return out


def reorder_top_level(kinds: list[str], rng: random.Random) -> list[str]:
    """Shuffle chunks that start at top-level-looking `def` / `class` tokens."""
    cuts = [i for i, k in enumerate(kinds) if k in ("def", "class")][::3]
    chunks = [kinds[a:b] for a, b in zip([0] + cuts, cuts + [len(kinds)])]
    head, rest = chunks[0], chunks[1:]
    rng.shuffle(rest)
    return head + [t for c in rest for t in c]


def partial_copy(source: list[str], host: list[str], fraction: float, rng: random.Random) -> list[str]:
    n = int(len(source) * fraction)
    start = rng.randrange(0, len(source) - n + 1)
    cut = rng.randrange(0, len(host) + 1)
    return host[:cut] + source[start : start + n] + host[cut:]


def build_cohort(n_honest: int = 100, n_plagiarised: int = 40, seed: int = 0) -> tuple[Cohort, set[tuple[str, str]], dict[tuple[str, str], str]]:
    """Return (cohort, true plagiarised pairs, disguise used per pair)."""
    rng = random.Random(seed)
    programs = stdlib_programs(n_honest + n_plagiarised, seed)
    honest, hosts = programs[:n_honest], programs[n_honest:]
    subs = list(honest)
    truth: set[tuple[str, str]] = set()
    kinds_used: dict[tuple[str, str], str] = {}
    # Each original is copied at most once, so the only plagiarised pairs are the planted ones.
    sources = rng.sample(honest, n_plagiarised)
    for i, src in enumerate(sources):
        kind = ["dead_code", "reorder", "dead_code+reorder", "partial_50"][i % 4]
        k = src.kinds
        if kind == "dead_code":
            k = insert_dead_code(k, every=4, rng=rng)
        elif kind == "reorder":
            k = reorder_top_level(k, rng)
        elif kind == "dead_code+reorder":
            k = insert_dead_code(reorder_top_level(k, rng), every=4, rng=rng)
        else:
            k = partial_copy(k, hosts[i].kinds, 0.5, rng)
        sid = f"plag{i:02d}_{kind}"
        subs.append(from_kinds(sid, k))
        pair = (min(src.submission.id, sid), max(src.submission.id, sid))
        truth.add(pair)
        kinds_used[pair] = kind
    return Cohort(submissions=subs), truth, kinds_used


# --------------------------------------------------------------------------------------------------
# Source-level Python disguises (real programs, so syntax-tree measures can be tested).
# ast.unparse drops comments and reformats the code, which is itself disguise T1.
# --------------------------------------------------------------------------------------------------

import ast  # noqa: E402


def stdlib_sources(count: int | None = None, seed: int = 0, min_tokens: int = 400, max_tokens: int = 6000) -> list[tuple[str, str]]:
    """(module name, source) of standard-library modules, same selection as `stdlib_programs`."""
    lib = Path(sysconfig.get_paths()["stdlib"])
    out = []
    for norm in stdlib_programs(count, seed, min_tokens, max_tokens):
        path = lib / (norm.submission.id.replace(".", "/") + ".py")
        out.append((norm.submission.id, path.read_text(errors="replace")))
    return out


def reorder_functions_source(source: str, rng: random.Random) -> str:
    """T5: shuffle top-level functions and classes among their own positions."""
    tree = ast.parse(source)
    slots = [i for i, node in enumerate(tree.body) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    moved = [tree.body[i] for i in slots]
    rng.shuffle(moved)
    for i, node in zip(slots, moved):
        tree.body[i] = node
    return ast.unparse(tree)


class _DeadCodeInserter(ast.NodeTransformer):
    def __init__(self, every: int, rng: random.Random) -> None:
        self.every, self.rng, self.count = every, rng, 0

    def _dead(self) -> ast.stmt:
        self.count += 1
        if self.rng.random() < 0.5:
            return ast.parse(f"_unused_{self.count} = {self.rng.randrange(100)}").body[0]
        return ast.parse(f"if False:\n    _unused_{self.count} = None").body[0]

    def _pad(self, body: list[ast.stmt]) -> list[ast.stmt]:
        out = []
        for i, stmt in enumerate(body, 1):
            out.append(stmt)
            if i % self.every == 0 and not isinstance(stmt, (ast.Return, ast.Raise, ast.Continue, ast.Break)):
                out.append(self._dead())
        return out

    def generic_visit(self, node: ast.AST) -> ast.AST:
        super().generic_visit(node)
        for name in ("body", "orelse", "finalbody"):
            value = getattr(node, name, None)
            if isinstance(value, list) and value and isinstance(value[0], ast.stmt):
                setattr(node, name, self._pad(value))
        return node


def insert_dead_code_source(source: str, every: int, rng: random.Random) -> str:
    """T6: insert a dead statement after every `every`-th statement of every block."""
    tree = _DeadCodeInserter(every, rng).visit(ast.parse(source))
    return ast.unparse(ast.fix_missing_locations(tree))
