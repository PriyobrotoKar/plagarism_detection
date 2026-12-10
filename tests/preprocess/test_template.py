from pathlib import Path

from codeplag.config import PreprocessConfig
from codeplag.preprocess import preprocess_cohort
from codeplag.types import Language, SourceFile, Submission

TEMPLATE = """import sys

def read_input():
    data = sys.stdin.read().split()
    n = int(data[0])
    values = [int(v) for v in data[1:n + 1]]
    return n, values

def solve(n, values):
    # TODO: implement
    pass
"""

STUDENT = TEMPLATE.replace("    # TODO: implement\n    pass\n", """    best = 0
    for i in range(n):
        if values[i] > best:
            best = values[i]
    return best
""")


def _sub(sid, text):
    return Submission(sid, Language.PYTHON, [SourceFile(Path(f"{sid}.py"), text)])


def test_template_code_removed_and_fraction_recorded():
    cfg = PreprocessConfig(min_tokens=0)
    without = preprocess_cohort([_sub("a", STUDENT)], config=cfg).submissions[0]
    cohort = preprocess_cohort([_sub("a", STUDENT)], template=_sub("tpl", TEMPLATE), config=cfg)
    norm = cohort.submissions[0]
    assert cohort.template is not None
    assert 0.4 < norm.template_fraction_removed < 0.9
    assert len(norm.tokens) < len(without.tokens)
    # The student's own loop survives.
    assert "for" in norm.kinds and ">" in norm.kinds
    # The template's input-reading code is gone.
    assert "stdin" not in norm.kinds


def test_unrelated_code_not_removed():
    other = "def f(a, b):\n    while a != b:\n        a, b = b, a % b\n    return a\n"
    cohort = preprocess_cohort([_sub("a", other)], template=_sub("tpl", TEMPLATE), config=PreprocessConfig(min_tokens=0))
    assert cohort.submissions[0].template_fraction_removed == 0.0


def test_trivial_submissions_flagged():
    cohort = preprocess_cohort([_sub("tiny", "x = 1\n"), _sub("real", STUDENT)])
    assert [s.submission.id for s in cohort.trivial] == ["tiny"]
    assert [s.submission.id for s in cohort.comparable] == ["real"]


def test_submission_equal_to_template_becomes_trivial():
    cohort = preprocess_cohort([_sub("copy", TEMPLATE)], template=_sub("tpl", TEMPLATE))
    assert cohort.submissions[0].tokens == []
    assert cohort.submissions[0].trivial
