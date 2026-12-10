"""Behaviour verification by differential testing (report §Synthetic Obfuscation, last paragraph).

The report verifies each variant "against the original program's test cases, where available".
Public benchmarks ship no test cases, so the original and the variant are both compiled and run on the
same inputs (given test inputs, or generated whitespace-separated integers), and must produce
identical stdout and exit codes. Inputs on which the original itself fails (crash, timeout, non-zero
exit) say nothing and are skipped.

Outcomes:
  verified      at least one input ran the original successfully, and the variant matched on all such inputs
  failed        the variant does not compile, or differs from the original on some input
  unverifiable  the original does not compile, or no input runs it successfully
"""

from __future__ import annotations

import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from codeplag.types import Language

TIMEOUT_S = 2.0
_JAVA_PUBLIC = re.compile(r"\bpublic\s+(?:final\s+|abstract\s+)*class\s+([A-Za-z_]\w*)")
_JAVA_CLASS = re.compile(r"\bclass\s+([A-Za-z_]\w*)")
_JAVA_MAIN = re.compile(r"\bstatic\s+void\s+main\s*\(")

# -ftrivial-auto-var-init=zero: student code often reads uninitialised locals (e.g. after a failed
# scanf/cin); zeroing them makes such programs deterministic, so a variant is judged on its own changes
# rather than on stack garbage that moves when the code layout changes.
_ZERO_INIT = ["-ftrivial-auto-var-init=zero"]
C_FLAGS = ["-std=gnu11", "-O1", "-w", "-Wno-error=implicit-function-declaration", "-Wno-error=implicit-int",
           "-Wno-error=int-conversion", *_ZERO_INIT]
CPP_FLAGS = ["-std=gnu++17", "-O1", "-w", *_ZERO_INIT]


class Outcome(str, Enum):
    VERIFIED = "verified"
    FAILED = "failed"
    UNVERIFIABLE = "unverifiable"


@dataclass
class RunResult:
    ok: bool
    stdout: str = ""
    returncode: int | None = None
    error: str = ""


@dataclass
class Verification:
    outcome: Outcome
    inputs_compared: int = 0
    reason: str = ""
    details: list[str] = field(default_factory=list)


def generate_inputs(rng: random.Random, count: int = 8) -> list[str]:
    """Integer inputs of several shapes: empty; a count followed by exactly that many values; a count
    followed by more values than announced; plain value lists (first value doubles as a large count)."""
    inputs = [""]
    for i in range(count - 1):
        n = rng.randrange(1, 13)
        values = [rng.randrange(-20, 121) for _ in range(n)]
        shape = i % 3
        if shape == 0:
            lines = [str(n), " ".join(map(str, values))]
        elif shape == 1:
            extra = [rng.randrange(-20, 121) for _ in range(rng.randrange(1, 5))]
            lines = [str(max(1, n - rng.randrange(1, 3))), " ".join(map(str, values + extra))]
        else:
            lines = [" ".join(map(str, values[j : j + 4])) for j in range(0, n, 4)]
        inputs.append("\n".join(lines) + "\n")
    return inputs


class _Program:
    """A compiled (or interpretable) program in its own temporary directory."""

    def __init__(self, source: str, language: Language, workdir: Path, prelude: str = "") -> None:
        self.language = language
        source = prelude + source
        self.workdir = workdir
        self.compile_error = ""
        self.cmd: list[str] = []
        workdir.mkdir(parents=True, exist_ok=True)
        if language is Language.PYTHON:
            path = workdir / "main.py"
            path.write_text(source)
            self.cmd = [sys.executable, "-I", str(path)]
        elif language in (Language.C, Language.CPP):
            ext, compiler, flags = (".c", "cc", C_FLAGS) if language is Language.C else (".cpp", "c++", CPP_FLAGS)
            path = workdir / f"main{ext}"
            path.write_text(source)
            exe = workdir / "main"
            r = subprocess.run([compiler, *flags, str(path), "-o", str(exe), "-lm"], capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                self.compile_error = r.stderr[-2000:]
            self.cmd = [str(exe)]
        elif language is Language.JAVA:
            public = _JAVA_PUBLIC.search(source)
            name = public.group(1) if public else "Main"
            path = workdir / f"{name}.java"
            path.write_text(source)
            r = subprocess.run(["javac", "-nowarn", "-encoding", "UTF-8", "-d", str(workdir), str(path)],
                               capture_output=True, text=True, timeout=120)
            if r.returncode != 0:
                self.compile_error = r.stderr[-2000:]
            main_class = self._java_main_class(source) or name
            self.cmd = ["java", "-Xshare:auto", "-XX:TieredStopAtLevel=1", "-cp", str(workdir), main_class]
        else:
            raise ValueError(language)

    @staticmethod
    def _java_main_class(source: str) -> str | None:
        """Name of the class whose body contains `static void main(`."""
        m = _JAVA_MAIN.search(source)
        if not m:
            return None
        before = list(_JAVA_CLASS.finditer(source[: m.start()]))
        return before[-1].group(1) if before else None

    def run(self, stdin: str) -> RunResult:
        if self.compile_error:
            return RunResult(False, error="compile error")
        env = {**os.environ, "PYTHONHASHSEED": "0", "LC_ALL": "C"}
        try:
            r = subprocess.run(self.cmd, input=stdin, capture_output=True, text=True, errors="replace", timeout=TIMEOUT_S,
                               cwd=self.workdir, env=env)
        except subprocess.TimeoutExpired:
            return RunResult(False, error="timeout")
        # C/C++: "ran" = not killed by a signal; a non-zero exit still counts, since `void main` (common in
        # student code) leaves the exit code undefined. Python/Java: exit code 0.
        ran = r.returncode >= 0 if self.language in (Language.C, Language.CPP) else r.returncode == 0
        return RunResult(ran, r.stdout, r.returncode, r.stderr[-500:])


def verify(original: str, variant: str, language: Language | str, inputs: list[str] | None = None,
           rng: random.Random | None = None, prelude: str = "") -> Verification:
    """Run original and variant on the same inputs; stdout must match, and the exit code too when the
    original exits with 0. `prelude` (e.g. #include lines a dataset stripped) is prepended to both."""
    language = Language(language)
    inputs = inputs if inputs is not None else generate_inputs(rng or random.Random(0))
    tmp = Path(tempfile.mkdtemp(prefix="codeplag-verify-"))
    try:
        orig = _Program(original, language, tmp / "a", prelude)
        if orig.compile_error:
            return Verification(Outcome.UNVERIFIABLE, reason="original does not compile", details=[orig.compile_error])
        var = _Program(variant, language, tmp / "b", prelude)
        if var.compile_error:
            return Verification(Outcome.FAILED, reason="variant does not compile", details=[var.compile_error])
        compared = nondeterministic = 0
        for stdin in inputs:
            expected = orig.run(stdin)
            if not expected.ok:
                continue
            again = orig.run(stdin)
            if again.stdout != expected.stdout or again.returncode != expected.returncode:
                nondeterministic += 1  # e.g. reads uninitialised memory: this input proves nothing
                continue
            got = var.run(stdin)
            compared += 1
            if got.stdout != expected.stdout or (expected.returncode == 0 and got.returncode != 0):
                return Verification(Outcome.FAILED, compared, reason="different behaviour",
                                    details=[f"input={stdin!r}", f"expected={expected.stdout!r}",
                                             f"got={got.stdout!r} rc={got.returncode} {got.error}"])
        if compared == 0:
            reason = "original is nondeterministic" if nondeterministic else "original fails on every input"
            return Verification(Outcome.UNVERIFIABLE, reason=reason)
        return Verification(Outcome.VERIFIED, compared)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
