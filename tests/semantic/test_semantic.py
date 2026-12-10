"""Semantic stage, tested with a stand-in encoder (hashed bag of words) so no model is needed."""

import hashlib
import re
from pathlib import Path

import numpy as np
import pytest

from codeplag.config import SemanticConfig
from codeplag.data import Pair, Program
from codeplag.preprocess import preprocess_cohort
from codeplag.semantic import (
    EmbeddingCache,
    build_profiles,
    chunk_source,
    score_candidates,
    score_pair,
)
from codeplag.semantic.similarity import SemanticProfile
from codeplag.semantic.train import evaluate, mine_examples, roc_auc
from codeplag.types import Language, PairScore, SourceFile, Submission

SEEDS = Path(__file__).resolve().parent.parent / "fixtures" / "seeds"


class BagEncoder:
    fingerprint = "bag-v1"
    max_tokens = 512

    def __init__(self):
        self.calls = 0

    def count_tokens(self, text):
        return len(re.findall(r"\w+|\S", text))

    def embed(self, texts):
        self.calls += len(texts)
        out = np.zeros((len(texts), 64), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[A-Za-z_]\w*", t):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        return out / np.where(norms == 0, 1, norms)


# ------------------------------------------------------------------------------------------ chunking
def test_chunks_are_functions_without_comments():
    code = (SEEDS / "c" / "primes.c").read_text()
    chunks = chunk_source("/* header */\n" + code, "c")
    assert [c.name for c in chunks] == ["is_prime", "gcd", "digit_sum", "main"]  # includes only: no <module>
    assert all("/*" not in c.text for c in chunks)
    first = chunks[0]
    assert code.splitlines()[first.start_line - 2].startswith("int is_prime")  # 1-based, after added line


def test_module_chunk_keeps_real_top_level_code():
    chunks = chunk_source("import sys\nTOTAL = 3\n\ndef f(x):\n    return x + TOTAL\n\nprint(f(1))\n", "python")
    assert [c.name for c in chunks] == ["f", "<module>"]
    assert "TOTAL = 3" in chunks[1].text and "print(f(1))" in chunks[1].text


def test_nested_functions_stay_inside_parent_and_java_constructors_count():
    py = chunk_source("def outer():\n    def inner():\n        return 1\n    return inner()\n", "python")
    assert [c.name for c in py] == ["outer"]
    java = chunk_source("class A { int v; A(int v) { this.v = v; } int get() { return v; } }", "java")
    assert [c.name for c in java] == ["A", "get", "<module>"]


def test_long_function_split_at_statements_with_overlap_and_signature():
    body = "\n".join(f"    int v{i} = {i} * {i};" for i in range(40))
    code = f"int big(void) {{\n{body}\n    return v0;\n}}\n"
    chunks = chunk_source(code, "c", count_tokens=lambda t: len(t.split()), max_tokens=60, overlap=10)
    assert len(chunks) > 2
    assert all(c.text.startswith("int big(void)") for c in chunks)
    assert chunks[1].start_line <= chunks[0].end_line  # windows overlap
    assert "return v0;" in chunks[-1].text
    covered = set()
    for c in chunks:
        covered |= set(range(c.start_line, c.end_line + 1))
    assert set(range(2, 43)) <= covered


# ---------------------------------------------------------------------------------------- similarity
def test_score_pair_features_and_evidence():
    a = SemanticProfile(chunk_source("def f():\n    return 1\n\ndef g():\n    return 2\n", "python"),
                        np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32))
    b = SemanticProfile(chunk_source("def h():\n    return 1\n", "python"), np.array([[1.0, 0.0]], dtype=np.float32))
    features, matches = score_pair(a, b)
    assert features == pytest.approx({"sem_sim": (0.5 + 1.0) / 2, "sem_max": 1.0, "sem_min_best": 0.0})
    assert matches[0].a_name == "f" and matches[0].b_name == "h" and matches[0].score == pytest.approx(1.0)
    assert score_pair(a, SemanticProfile([], np.zeros((0, 2))))[0]["sem_sim"] == 0.0


def _sub(sid, path, lang):
    return Submission(sid, Language(lang), [SourceFile(Path(path.name), path.read_text())])


def test_score_candidates_on_cohort_and_cache_reuse(tmp_path):
    subs = [_sub(f"{lang}-{p.stem}", p, lang) for lang in ("python", "java") for p in sorted((SEEDS / lang).iterdir())]
    cohort = preprocess_cohort(subs)
    enc, cache = BagEncoder(), EmbeddingCache(tmp_path / "emb.npz")
    pairs = [PairScore("python-stats", "python-stats"), PairScore("python-stats", "java-Primes")]
    score_candidates(cohort, pairs, enc, SemanticConfig(), cache=cache)
    assert pairs[0].features["sem_sim"] == pytest.approx(1.0, abs=1e-6)
    assert pairs[1].features["sem_sim"] < 0.9
    assert pairs[0].chunk_matches and pairs[0].chunk_matches[0].score == pytest.approx(1.0, abs=1e-6)
    first_calls = enc.calls
    cache.save()
    again = EmbeddingCache(tmp_path / "emb.npz")
    build_profiles(cohort, enc, cache=again)
    assert enc.calls == first_calls and again.misses == 0  # everything came from the saved cache


def test_template_chunks_are_dropped():
    template_fn = "def read_input():\n    return [int(x) for x in input().split()]\n"
    subs = [Submission(n, Language.PYTHON, [SourceFile(Path("a.py"), template_fn + body)])
            for n, body in [("s1", "\ndef solve(xs):\n" + "".join(f"    xs.append(xs[{k}] * {k} + len(xs))\n" for k in range(12))
                                     + "    return sum(xs) * 2\n"),
                            ("s2", "\ndef answer(values):\n" + "".join(f"    values.insert(0, values[-{k + 1}] - {k})\n" for k in range(12))
                                     + "    return max(values) - min(values)\n")]]
    template = Submission("t", Language.PYTHON, [SourceFile(Path("a.py"), template_fn)])
    cohort = preprocess_cohort(subs, template=template)
    profiles = build_profiles(cohort, BagEncoder())
    assert [c.name for c in profiles["s1"].chunks] == ["solve"]


# -------------------------------------------------------------------------------------------- training
def test_roc_auc_matches_definition():
    assert roc_auc(np.array([0.9, 0.8, 0.1, 0.2]), np.array([1, 1, 0, 0])) == 1.0
    assert roc_auc(np.array([0.1, 0.9]), np.array([1, 0])) == 0.0
    assert roc_auc(np.array([0.5, 0.5]), np.array([1, 0])) == 0.5
    rng = np.random.default_rng(0)
    s, y = rng.random(200), rng.integers(0, 2, 200)
    brute = np.mean([(a > b) + 0.5 * (a == b) for a in s[y == 1] for b in s[y == 0]])
    assert roc_auc(s, y) == pytest.approx(brute)


def test_mine_examples_hard_negative_is_same_problem_other_family():
    progs = {}
    for author in range(3):
        progs[f"p/a{author}"] = Program(f"p/a{author}", "p", "python", "x = 1", "t")
    progs["p/a0~v0"] = Program("p/a0~v0", "p", "python", "x = 2", "t", family_id="p/a0", transforms=["T2"])
    pairs = [Pair("p/a0", "p/a0~v0", 1, "obfuscated", "p", "p", split="train"),
             Pair("p/a1", "p/a2", 0, "hard_negative", "p", "p", split="train")]
    (ex,) = mine_examples(progs, pairs, "train", __import__("random").Random(0))
    assert ex.anchor == "p/a0" and ex.hard_negative in {"p/a1", "p/a2"}


def test_evaluate_reports_hard_negative_fpr():
    pairs = [Pair("a", "b", 1, "obfuscated", "p", "p")] * 10 + [Pair("c", "d", 0, "hard_negative", "p", "p")] * 10
    scores = np.array([0.9] * 10 + [0.95] * 2 + [0.1] * 8)
    m = evaluate(lambda ps: scores, pairs)
    assert m["hard_negative_fpr_at_recall_0.9"] == pytest.approx(0.2)
    assert m["roc_auc_vs_hard"] == pytest.approx(roc_auc(scores, np.array([1] * 10 + [0] * 10)))


def test_info_nce_prefers_matching_pairs():
    torch = pytest.importorskip("torch")
    from codeplag.semantic.train import info_nce

    a = torch.nn.functional.normalize(torch.eye(4), dim=-1)
    good = info_nce(torch, a, a.clone(), None, 0.05)
    bad = info_nce(torch, a, a.roll(1, 0), None, 0.05)
    assert float(good) < 0.01 < float(bad)
