import json
import random
from pathlib import Path

import pytest

from codeplag.cluster import find_clusters, likely_source
from codeplag.eval.synthetic import (
    insert_dead_code_source,
    reorder_functions_source,
    stdlib_sources,
)
from codeplag.pipeline import Pipeline
from codeplag.report import DISCLAIMER
from codeplag.types import Language, PairScore, SourceFile, Submission


def P(a, b, p, cab=0.0, cba=0.0):
    return PairScore(a, b, features={"lex_containment_ab": cab, "lex_containment_ba": cba}, probability=p)


def test_two_groups_and_singletons():
    pairs = [P("a", "b", 0.9), P("b", "c", 0.95), P("a", "c", 0.8), P("x", "y", 0.99), P("c", "x", 0.2), P("m", "n", 0.4)]
    clusters = find_clusters(pairs, threshold=0.5)
    assert [c.members for c in clusters] == [["a", "b", "c"], ["x", "y"]]
    assert clusters[0].mean_probability == pytest.approx((0.9 + 0.95 + 0.8) / 3)


def test_source_by_timestamp_then_containment():
    pairs = {("s", "t"): P("s", "t", 0.9, cab=0.95, cba=0.6), ("s", "u"): P("s", "u", 0.9, cab=0.9, cba=0.5),
             ("t", "u"): P("t", "u", 0.9, cab=0.6, cba=0.6)}
    assert likely_source(["s", "t", "u"], pairs)[0] == "s"
    assert likely_source(["s", "t", "u"], pairs, {"s": 3.0, "t": 1.0, "u": 2.0}) == ("t", "earliest submission time")


@pytest.fixture(scope="module")
def planted():
    """30 unrelated stdlib modules plus a planted group of four (an original and three disguised copies)."""
    srcs = stdlib_sources(30, seed=5)
    subs = [Submission(n.replace(".", "_"), Language.PYTHON, [SourceFile(Path("main.py"), s)]) for n, s in srcs]
    rng = random.Random(0)
    base = srcs[0][1]
    copies = [reorder_functions_source(base, rng), insert_dead_code_source(base, 4, rng),
              reorder_functions_source(insert_dead_code_source(base, 3, rng), rng)]
    subs += [Submission(f"copy{i}", Language.PYTHON, [SourceFile(Path("main.py"), c)]) for i, c in enumerate(copies, 1)]
    return subs, srcs[0][0].replace(".", "_")


def test_planted_group_recovered_as_one_cluster_and_report_written(planted, tmp_path):
    subs, original = planted
    result = Pipeline(semantic=False, fusion_dir=None).run(subs)
    assert [c.members for c in result.clusters] == [sorted(["copy1", "copy2", "copy3", original])]
    out = result.write(tmp_path)
    data = json.loads((out / "results.json").read_text())
    assert data["disclaimer"] == DISCLAIMER and data["clusters"][0]["members"] == result.clusters[0].members
    index = (out / "index.html").read_text()
    assert "Evidence, not a verdict" in index and "copy1" in index
    # pair pages highlight the reported line ranges, and every page carries the disclaimer
    top = data["pairs"][0]
    page = next(p for p in sorted((out / "pairs").glob("*.html")) if f"{top['a']} ↔ {top['b']}" in p.read_text())
    html = page.read_text()
    assert DISCLAIMER.split(".")[0] in html
    region = next(r for r in top["regions"] if r["kind"] == "gst")
    file_index, first, last = region["a"][0]
    assert f'id="a-f{file_index}-l{first}" style="background:' in html
    assert f'id="a-f{file_index}-l{last}" style="background:' in html
    assert "http://" not in html and "https://" not in html  # offline: no external resources
