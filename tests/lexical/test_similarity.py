import math
from pathlib import Path

import pytest

from codeplag.config import LexicalConfig, PreprocessConfig
from codeplag.lexical import FingerprintIndex, compare_pair, generate_candidates, lexical_features
from codeplag.preprocess import normalise, preprocess_cohort
from codeplag.types import Language, SourceFile, Submission

JAVA_A = """public class Main {
    /** Sums an array and prints the maximum. */
    static int total(int[] arr) { int s = 0; for (int x : arr) { s += x; } return s; }
    static int largest(int[] arr) { int m = arr[0]; for (int i = 1; i < arr.length; i++) { if (arr[i] > m) m = arr[i]; } return m; }
    public static void main(String[] args) { int[] a = {3, 1, 4}; System.out.println(total(a) + " " + largest(a)); }
}"""
JAVA_RENAMED = """public class Solution
{
    // copied and renamed
    static int computeSum(int[] values)
    {
        int result = 0;
        for (int v : values) { result += v; }
        return result;
    }
    static int maxOf(int[] data)
    {
        int best = data[0];
        for (int k = 1; k < data.length; k++) { if (data[k] > best) best = data[k]; }
        return best;
    }
    public static void main(String[] argv) { int[] q = {9, 9, 9}; System.out.println(computeSum(q) + "," + maxOf(q)); }
}"""
JAVA_UNRELATED = """import java.util.*;
public class Graph {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int n = sc.nextInt();
        List<List<Integer>> adj = new ArrayList<>();
        for (int i = 0; i < n; i++) adj.add(new ArrayList<>());
        Deque<Integer> queue = new ArrayDeque<>();
        boolean[] seen = new boolean[n];
        queue.add(0); seen[0] = true;
        while (!queue.isEmpty()) { int u = queue.poll(); for (int v : adj.get(u)) if (!seen[v]) { seen[v] = true; queue.add(v); } }
    }
}"""


def _java(sid, text):
    return Submission(sid, Language.JAVA, [SourceFile(Path("Main.java"), text)])


def test_renamed_copy_scores_one_unrelated_scores_zero():
    a, b, c = (normalise(_java(s, t)) for s, t in [("a", JAVA_A), ("b", JAVA_RENAMED), ("c", JAVA_UNRELATED)])
    assert compare_pair(a, b)["lex_jaccard_idf"] == pytest.approx(1.0)
    assert compare_pair(a, c)["lex_jaccard_idf"] == pytest.approx(0.0, abs=0.05)


def test_idf_formula_and_small_cohort_fallback():
    docs = {f"d{i}": {1, 100 + i} for i in range(20)}  # fingerprint 1 in every document
    docs["d0"] |= {7}
    docs["d1"] |= {7}
    index = FingerprintIndex.build(docs)
    assert index.idf(1) == pytest.approx(0.0)  # ubiquitous -> no weight
    assert index.idf(7) == pytest.approx(math.log(21 / 3))
    small = FingerprintIndex.build({"a": {1, 2}, "b": {1, 3}})
    assert small.uniform and small.idf(1) == 1.0


def test_containment_is_asymmetric():
    feats = lexical_features({1, 2}, {1, 2, 3, 4, 5, 6}, lambda h: 1.0)
    assert feats["lex_containment_ab"] == 1.0
    assert feats["lex_containment_ba"] == pytest.approx(2 / 6)
    assert feats["lex_jaccard_raw"] == pytest.approx(2 / 6)


def test_shared_boilerplate_is_down_weighted_in_cohort():
    """Every submission starts with the same input-reading block; only the copied pair should stand out
    and the shared block must carry (almost) no IDF weight."""
    from codeplag.eval.synthetic import from_kinds, stdlib_programs

    boiler = normalise(Submission("b", Language.PYTHON, [SourceFile(Path("b.py"),
        "import sys\ndata = sys.stdin.read().split()\nn = int(data[0])\n"
        "values = [int(v) for v in data[1:n + 1]]\nqueries = [int(v) for v in data[n + 1:]]\n")])).kinds
    programs = stdlib_programs(15, seed=3)
    subs = [from_kinds(p.submission.id, boiler + p.kinds) for p in programs]
    subs.append(from_kinds("copy", boiler + programs[5].kinds))
    from codeplag.preprocess import Cohort

    result = generate_candidates(Cohort(subs))
    top = result.candidates[0]
    assert {top.a, top.b} == {programs[5].submission.id, "copy"}
    assert top.features["lex_jaccard_idf"] == pytest.approx(1.0)
    shared = set.intersection(*(result.index.docs[s.submission.id] for s in subs))
    assert shared, "boilerplate should produce fingerprints common to all submissions"
    assert all(result.index.idf(h) == 0.0 for h in shared)


def test_template_fingerprints_removed_from_cohort():
    tpl = "import sys\n\ndef read():\n    data = sys.stdin.read().split()\n    return [int(x) for x in data]\n\ndef main():\n    values = read()\n"
    a = tpl + "    print(sum(values))\n"
    b = tpl + "    print(max(values) - min(values))\n"
    subs = [Submission(s, Language.PYTHON, [SourceFile(Path("a.py"), t)]) for s, t in [("a", a), ("b", b)]]
    cfg = PreprocessConfig(min_tokens=0)
    lex = LexicalConfig(k=8, w=4)
    without = generate_candidates(preprocess_cohort(subs, config=cfg), lex)
    template = Submission("t", Language.PYTHON, [SourceFile(Path("t.py"), tpl)])
    with_tpl = generate_candidates(preprocess_cohort(subs, template=template, config=cfg), lex)
    assert without.candidates and without.candidates[0].features["lex_jaccard_idf"] > 0.5
    assert not with_tpl.candidates or with_tpl.candidates[0].features["lex_jaccard_idf"] < 0.2
