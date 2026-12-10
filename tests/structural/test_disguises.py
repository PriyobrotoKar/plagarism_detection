"""Acceptance tests on real programs (Python standard library) with source-level disguises."""

import ast
import random
import statistics
from pathlib import Path

import pytest

from codeplag.config import LexicalConfig, PreprocessConfig, StructuralConfig
from codeplag.eval.synthetic import (
    insert_dead_code_source,
    reorder_functions_source,
    stdlib_sources,
)
from codeplag.lexical import compare_pair, generate_candidates
from codeplag.preprocess import normalise, preprocess_cohort
from codeplag.structural import build_profile, score_candidates, score_pair
from codeplag.types import Language, SourceFile, Submission

CFG = StructuralConfig()


def _norm(sid, src):
    return normalise(Submission(sid, Language.PYTHON, [SourceFile(Path(f"{sid}.py"), src)]))


@pytest.fixture(scope="module")
def modules():
    # Baseline is the original after ast.unparse, so only the disguise differs between the two sides.
    return [(name, ast.unparse(ast.parse(src))) for name, src in stdlib_sources(12, seed=1)]


def test_reordered_functions_keep_high_gst(modules):
    """Acceptance (T5): reordering top-level functions keeps S_gst >= 0.9."""
    rng = random.Random(0)
    for name, src in modules:
        a, b = _norm(name, src), _norm(name + "_r", reorder_functions_source(src, rng))
        f, _ = score_pair(build_profile(a, CFG), build_profile(b, CFG))
        assert f["struct_gst"] >= 0.9, name
        assert f["struct_ast_dice"] >= 0.95, name


def test_dead_code_hurts_structural_measures_far_less_than_lexical(modules):
    """T6: dead statements inserted every 2 statements of every block.

    Measured finding: winnowing collapses, both structural measures hold up, and GST holds up slightly
    better than AST Dice (each insertion changes the hash of its enclosing block and adds new subtrees).
    """
    rng = random.Random(0)
    lex, gst, ast_dice = [], [], []
    for name, src in modules:
        a, b = _norm(name, src), _norm(name + "_d", insert_dead_code_source(src, 2, rng))
        f, _ = score_pair(build_profile(a, CFG), build_profile(b, CFG))
        lex.append(compare_pair(a, b)["lex_jaccard_raw"])
        gst.append(f["struct_gst"])
        ast_dice.append(f["struct_ast_dice"])
    assert statistics.mean(lex) < 0.35
    assert statistics.mean(gst) > 0.75 and statistics.mean(ast_dice) > 0.65
    assert statistics.mean(ast_dice) > 2 * statistics.mean(lex)


def test_unrelated_programs_score_low(modules):
    profiles = [build_profile(_norm(n, s), CFG) for n, s in modules[:6]]
    for i in range(len(profiles)):
        for j in range(i + 1, len(profiles)):
            f, _ = score_pair(profiles[i], profiles[j])
            assert f["struct_gst"] < 0.35 and f["struct_ast_dice"] < 0.35


def test_score_candidates_adds_features_and_tiles(modules):
    rng = random.Random(1)
    subs = [Submission(n, Language.PYTHON, [SourceFile(Path("a.py"), s)]) for n, s in modules]
    name, src = modules[0]
    subs.append(Submission("copy", Language.PYTHON, [SourceFile(Path("a.py"), insert_dead_code_source(src, 4, rng))]))
    cohort = preprocess_cohort(subs, config=PreprocessConfig())
    lexical = generate_candidates(cohort, LexicalConfig())
    scored = score_candidates(cohort, lexical.candidates)
    pair = next(p for p in scored if {p.a, p.b} == {name, "copy"})
    assert pair.features["struct_gst"] > 0.85
    assert pair.matches and all(m.source == "gst" for m in pair.matches)
    assert set(pair.features) >= {"lex_jaccard_idf", "struct_gst", "struct_ast_dice", "struct_cf_similarity"}
