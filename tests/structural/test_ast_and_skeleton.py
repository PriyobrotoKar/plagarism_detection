from pathlib import Path

from codeplag.config import StructuralConfig
from codeplag.preprocess import normalise
from codeplag.structural import build_profile, matching_regions, score_pair
from codeplag.types import Language, SourceFile, Submission

CFG = StructuralConfig()


def _profile(code, lang="python", cfg=CFG, template_hashes=None):
    sub = Submission("x", Language(lang), [SourceFile(Path("a"), code)])
    return build_profile(normalise(sub), cfg, template_hashes)


def test_renamed_and_recommented_copy_identical():
    a = _profile("def f(a, b):\n    # sum\n    for i in range(a):\n        b = b + i * 2\n    return b\n")
    b = _profile('def g(x, y):\n    """doc"""\n    for k in range(x):\n        y = y + k * 2\n    return y\n')
    f, _ = score_pair(a, b)
    assert f["struct_ast_dice"] == 1.0 and f["struct_cf_similarity"] == 1.0 and f["struct_gst"] == 1.0


def test_commutative_operands_match_but_non_commutative_do_not():
    base = "def f(a, b):\n    if a > 0:\n        return {}\n    return 0\n"
    plus_ab, plus_ba = _profile(base.format("a * 3 + b")), _profile(base.format("b + a * 3"))
    minus_ab, minus_ba = _profile(base.format("a * 3 - b")), _profile(base.format("b - a * 3"))
    assert score_pair(plus_ab, plus_ba)[0]["struct_ast_dice"] == 1.0
    assert score_pair(minus_ab, minus_ba)[0]["struct_ast_dice"] < 1.0


def test_commutative_in_c_and_java():
    c = "int f(int a, int b) { if (a == b) { return a * (b + 1); } return 0; }"
    c_swapped = "int f(int a, int b) { if (b == a) { return (1 + b) * a; } return 0; }"
    assert score_pair(_profile(c, "c"), _profile(c_swapped, "c"))[0]["struct_ast_dice"] == 1.0
    j = "class A { int f(int a, int b) { if (a != b && a > 0) { return a + b; } return 0; } }"
    j_swapped = "class A { int f(int a, int b) { if (a > 0 && b != a) { return b + a; } return 0; } }"
    assert score_pair(_profile(j, "java"), _profile(j_swapped, "java"))[0]["struct_ast_dice"] == 1.0


def test_small_subtrees_below_min_height_ignored():
    shallow = _profile("x = 1\n")
    assert len(shallow.subtrees) == 1  # only the module root reaches height 3
    assert len(_profile("x = 1\n", cfg=StructuralConfig(ast_min_height=1)).subtrees) > 1


def test_template_subtrees_excluded():
    template = "def read():\n    data = input().split()\n    return [int(v) for v in data]\n"
    tpl_hashes = set(_profile(template).subtrees.counts)
    student = template + "def solve(v):\n    best = 0\n    for x in v:\n        if x > best:\n            best = x\n    return best\n"
    with_tpl, without = _profile(student, template_hashes=tpl_hashes), _profile(student)
    assert len(with_tpl.subtrees) < len(without.subtrees)
    assert not set(with_tpl.subtrees.counts) & tpl_hashes


def test_loop_construct_replacement_keeps_skeleton():
    """T8: for <-> while changes the AST but the control-flow skeleton stays close."""
    a = _profile("int f(int n){ int s = 0; for (int i = 0; i < n; i++) { s += g(i); } return s; }", "c")
    b = _profile("int f(int n){ int s = 0; int i = 0; while (i < n) { s += g(i); i++; } return s; }", "c")
    f, _ = score_pair(a, b)
    assert a.skeleton == b.skeleton == "LCR"
    assert f["struct_cf_similarity"] == 1.0 and f["struct_ast_dice"] < 1.0


def test_matching_regions_are_maximal_and_point_at_lines():
    code = "def f(v):\n    s = 0\n    for x in v:\n        s += x * x\n    return s\n"
    a, b = _profile(code), _profile("import os\n\n" + code)
    regions = matching_regions(a.subtrees, b.subtrees)
    assert len(regions) == 1
    la, lb = regions[0]
    assert (la.first_line, la.last_line) == (1, 5) and (lb.first_line, lb.last_line) == (3, 7)
