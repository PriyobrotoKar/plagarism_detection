"""Acceptance: every transform has an input -> output test, its output still parses, and on the seed
programs its output behaves exactly like the original (differential testing)."""

import random
from pathlib import Path

import pytest

from codeplag.obfuscate import TRANSFORMS, Outcome, Source, verify
from codeplag.types import EXTENSIONS, Language

SEEDS = Path(__file__).resolve().parent.parent / "fixtures" / "seeds"


def apply(tid, code, lang, seed=0):
    out = TRANSFORMS[tid].apply(code, Language(lang), random.Random(seed))
    assert out is not None, f"{tid} found no site"
    assert not Source(out, Language(lang)).has_errors(), out
    return out


def apply_until(tid, code, lang, predicate, tries=30):
    for seed in range(tries):
        out = TRANSFORMS[tid].apply(code, Language(lang), random.Random(seed))
        if out is not None and predicate(out):
            assert not Source(out, Language(lang)).has_errors(), out
            return out
    raise AssertionError(f"{tid}: no output satisfied the check in {tries} tries")


C_LOOP = "int f(int n) {\n    int s = 0;\n    for (int i = 0; i < n; i++) {\n        s += i;\n    }\n    return s;\n}\n"


def test_t1_comments_and_layout():
    code = "def f(a):\n    # add one\n    return a + 1\n"
    out = apply_until("T1", code, "python", lambda o: "# add one" not in o or o.count("\n") != code.count("\n"))
    assert out != code


def test_t2_renames_declared_names_not_library_calls():
    code = 'import java.util.*;\nclass A { static int total(int[] arr) { int s = 0; for (int x : arr) s += x; System.out.println(s); return s; } }'
    out = apply("T2", code, "java")
    assert "System.out.println" in out
    assert sum(name not in out for name in ("total", "arr", "s +=", "int x")) >= 1


def test_t2_does_not_rename_attribute_of_library_object():
    code = "def f(xs):\n    tally = 0\n    tally += xs.tally(1)\n    return tally\n"
    out = apply_until("T2", code, "python", lambda o: "tally = 0" not in o)
    assert ".tally(1)" in out  # the local was renamed, the attribute was not


def test_t3_hex_and_scientific_literals():
    out = apply_until("T3", "double f() { int a = 10; double b = 0.5; return a * b; }", "c",
                      lambda o: "0xa" in o and "5e-1" in o)
    assert "0xa" in out and "5e-1" in out


def test_t4_swaps_independent_statements_only():
    code = "def f():\n    a = 1\n    b = 2\n    c = a + b\n    return c\n"
    out = apply("T4", code, "python")
    assert out.index("b = 2") < out.index("a = 1") < out.index("c = a + b")


def test_t5_reorders_functions_and_adds_prototypes_in_c():
    code = "int g(int x) { return x * 2; }\nint h(int x) { return g(x) + 1; }\nint main(void) { return h(1); }\n"
    out = apply("T5", code, "c")
    assert "int g(int x);" in out and "int h(int x);" in out


def test_t6_inserts_dead_code():
    out = apply("T6", "class A { int f() { int a = 1; int b = a + 1; return b; } }", "java")
    assert out.count(";") > 3


def test_t7_extracts_body_into_helper():
    out = apply("T7", "def area(w, h):\n    return w * h\n", "python")
    assert out.count("def ") == 2 and "return " in out.splitlines()[1]


def test_t8_for_to_while_in_c_and_python():
    assert "while (" in apply_until("T8", C_LOOP, "c", lambda o: "while" in o)
    py = "def f(n):\n    s = 0\n    for i in range(n):\n        s += i\n    return s\n"
    out = apply("T8", py, "python")
    assert "while i <" in out and "i += 1" in out


def test_t9_if_chain_to_switch_and_ternary():
    chain = "char g(int k) { char c; if (k == 1) c = 'a'; else if (k == 2) c = 'b'; else c = 'z'; return c; }"
    assert "switch (k)" in apply_until("T9", chain, "c", lambda o: "switch" in o)
    py = "def f(x):\n    if x > 0:\n        y = 1\n    else:\n        y = 2\n    return y\n"
    assert "y = (1) if (x > 0) else (2)" in apply("T9", py, "python")


def test_t10_equivalent_expressions():
    out = apply_until("T10", C_LOOP, "c", lambda o: "i += 1" in o)
    assert "i += 1" in out
    out = apply_until("T10", "def f(a, b):\n    return a < b\n", "python", lambda o: "b > a" in o)
    assert "b > a" in out


def test_no_site_returns_none():
    assert TRANSFORMS["T9"].apply("x = 1\n", Language.PYTHON, random.Random(0)) is None


@pytest.mark.parametrize("tid", list(TRANSFORMS))
@pytest.mark.parametrize("lang", ["python", "c"])
def test_transform_preserves_behaviour_on_seeds(tid, lang):
    checked = 0
    for path in sorted((SEEDS / lang).glob("*.*")):
        source = path.read_text()
        out = TRANSFORMS[tid].apply(source, Language(lang), random.Random(7))
        if out is None:
            continue
        result = verify(source, out, Language(lang), rng=random.Random(1))
        assert result.outcome is Outcome.VERIFIED, (path.name, result.reason, result.details)
        checked += 1
    if tid not in ("T4", "T8"):
        assert checked >= 1


def test_t7_recursive_c_function_still_compiles():
    code = ("#include <stdio.h>\nint count = 0;\nvoid divide(int f, int n)\n{\n    if (n == 1) count++;\n"
            "    for (int i = f; i <= n; i++) if (n % i == 0) divide(i, n / i);\n}\n"
            "int main(void) { divide(2, 12); printf(\"%d\\n\", count); return 0; }\n")
    out = apply("T7", code, "c")
    assert "void divide(int f, int n);" in out
    assert verify(code, out, "c").outcome is Outcome.VERIFIED
