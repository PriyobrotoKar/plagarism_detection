import random
from pathlib import Path

import pytest

from codeplag.obfuscate import (
    TRANSFORMS,
    Outcome,
    generate_inputs,
    generate_variants,
    obfuscate,
    verify,
)
from codeplag.obfuscate.base import Source
from codeplag.types import Language

SEEDS = Path(__file__).resolve().parent.parent / "fixtures" / "seeds"


def test_verify_detects_behaviour_change_and_compile_errors():
    src = (SEEDS / "c" / "primes.c").read_text()
    assert verify(src, src, Language.C).outcome is Outcome.VERIFIED
    changed = src.replace("if (count > 2)", "if (count > 3)")
    assert verify(src, changed, Language.C).outcome is Outcome.FAILED
    broken = src.replace("return 1;", "return 1")
    assert verify(src, broken, Language.C).reason == "variant does not compile"


def test_verify_unverifiable_when_original_cannot_run():
    assert verify("int main( {", "int main( {", Language.C).outcome is Outcome.UNVERIFIABLE
    crash = "import sys\nraise SystemExit(3)\n"
    assert verify(crash, crash, Language.PYTHON).outcome is Outcome.UNVERIFIABLE


def test_verify_java_uses_public_class_name_for_file():
    src = (SEEDS / "java" / "Primes.java").read_text()
    renamed = src.replace("public class Primes", "public class Renamed")
    assert verify(src, renamed, Language.JAVA).outcome is Outcome.VERIFIED


def test_generated_inputs_cover_shapes():
    inputs = generate_inputs(random.Random(0), 8)
    assert inputs[0] == "" and len(inputs) == 8
    first_counts = [int(i.split()[0]) for i in inputs[1:] if "\n" in i.strip()]
    assert first_counts


def test_obfuscate_labels_applied_transforms_and_respects_count():
    src = (SEEDS / "python" / "stats.py").read_text()
    for seed in range(5):
        v = obfuscate(src, "python", random.Random(seed), n_transforms=3)
        assert len(v.transforms) == 3 and set(v.transforms) <= set(TRANSFORMS)
        assert not Source(v.source, Language.PYTHON).has_errors()
        assert v.clone_type >= 1


@pytest.mark.parametrize("lang, name", [("java", "Grades.java"), ("cpp", "stats.cpp")])
def test_composed_variants_verify(lang, name):
    """Acceptance: composed variants keep behaviour (the report's >= 95 % target; seeds reach 100 %)."""
    src = (SEEDS / lang / name).read_text()
    variants = generate_variants(src, lang, 4, random.Random(3))
    assert len(variants) == 4
    assert all(v.verification.outcome is Outcome.VERIFIED for v in variants)


def test_verify_skips_nondeterministic_inputs_and_accepts_string_language():
    """Reading uninitialised memory prints stack garbage that differs between runs: not evidence."""
    src = "#include <stdio.h>\n#include <stdlib.h>\nint main(void) { int *p = malloc(4); printf(\"%p\\n\", (void *)p); return 0; }\n"
    r = verify(src, src, "c")
    assert r.outcome is Outcome.UNVERIFIABLE and r.reason == "original is nondeterministic"


def test_verify_prelude_and_void_main():
    src = "void main() { int n; if (scanf(\"%d\", &n) == 1) printf(\"%d\\n\", n * 2); }\n"
    r = verify(src, src.replace("n * 2", "2 * n"), "c", prelude="#include <stdio.h>\n")
    assert r.outcome is Outcome.VERIFIED
