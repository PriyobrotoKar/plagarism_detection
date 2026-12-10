from pathlib import Path

import pytest

from codeplag.preprocess import normalise, normalise_text
from codeplag.types import Language, SourceFile, Submission

# Report Fig. "Token abstraction removes differences in identifiers, comments and layout".
PY_ORIGINAL = """def total(arr):
    s = 0  # running sum
    for x in arr:
        s += x
    return s
"""
PY_RENAMED = """def compute_sum(values):
    result = 0
    for v in values: result += v
    return result
"""

# Renamed + reformatted + re-commented copies for the other three languages.
PAIRS = {
    "c": (
        """#include <stdio.h>
/* sum of array */
int total(int arr[], int n) {
    int s = 0;
    for (int i = 0; i < n; i++) { s += arr[i]; }
    printf("%d\\n", s);
    return s;
}""",
        """#include <stdio.h>
int compute_sum(int values[], int len)
{
  int result = 0;   // accumulator
  for (int k = 0; k < len; k++)
  {
    result += values[k];
  }
  printf("total=%d\\n", result);
  return result;
}""",
    ),
    "cpp": (
        """#include <iostream>
#include <vector>
using namespace std;
int total(const vector<int>& a) { int s = 0; for (int x : a) s += x; cout << s << endl; return s; }""",
        """#include <iostream>
#include <vector>
using namespace std;
// renamed copy
int compute_sum(const vector<int>& values)
{
    int result = 0;
    for (int v : values)
        result += v;
    cout << result << endl;
    return result;
}""",
    ),
    "java": (
        """public class Main {
    /** Sums an array. */
    static int total(int[] arr) { int s = 0; for (int x : arr) { s += x; } System.out.println(s); return s; }
}""",
        """public class Solution
{
    // compute the sum
    static int computeSum(int[] values)
    {
        int result = 0;
        for (int v : values)
        {
            result += v;
        }
        System.out.println(result);
        return result;
    }
}""",
    ),
}


def test_report_example_python():
    expected = "def ID ( ID ) : ID = NUM for ID in ID : ID += ID return ID".split()
    assert normalise_text(PY_ORIGINAL, "python") == expected
    assert normalise_text(PY_RENAMED, "python") == expected


@pytest.mark.parametrize("lang", sorted(PAIRS))
def test_renamed_reformatted_pairs_identical(lang):
    a, b = PAIRS[lang]
    assert normalise_text(a, lang) == normalise_text(b, lang)


def test_comments_and_docstrings_removed():
    kinds = normalise_text('def f():\n    """docstring"""\n    # comment\n    return 1\n', "python")
    assert kinds == "def ID ( ) : return NUM".split()
    assert "STR" not in normalise_text("int x = 1; /* a */ // b\n", "c")


def test_literals_abstracted():
    assert normalise_text('x = "hi" + \'c\' + 3.5 + 0x1F', "python") == "ID = STR + STR + NUM + NUM".split()
    assert normalise_text("char c = 'a'; long n = 0x1FL;", "java")[-2] == "NUM"


@pytest.mark.parametrize(
    "lang, code, kept",
    [
        ("python", "print(len(x))\nimport math\nmath.sqrt(4)", {"print", "len", "math", "sqrt"}),
        ("c", 'int main(){ printf("x"); scanf("%d", &n); return NULL == p; }', {"printf", "scanf", "NULL"}),
        ("cpp", "int main(){ std::vector<int> v; v.push_back(1); cout << endl; }", {"std", "vector", "push_back", "cout", "endl"}),
        ("java", 'class A{ void m(){ System.out.println("x"); Math.max(1,2); } }', {"System", "out", "println", "Math", "max"}),
    ],
)
def test_library_calls_kept(lang, code, kept):
    assert kept <= set(normalise_text(code, lang))


def test_user_identifier_named_like_library_is_abstracted_outside_calls():
    # `max` used as a plain variable must become ID; only call/member uses are kept.
    assert normalise_text("max = 3\nprint(max)", "python") == "ID = NUM print ( ID )".split()


def test_syntax_error_still_tokenised():
    sub = Submission("s", Language.PYTHON, [SourceFile(Path("a.py"), "def f(:\n    x = \n    return 1\n")])
    norm = normalise(sub)
    assert norm.error_nodes > 0
    assert len(norm.tokens) >= 5


def test_token_positions_map_back_to_source():
    text = "int main() {\n    int count = 10;\n    return count;\n}\n"
    sub = Submission("s", Language.C, [SourceFile(Path("a.c"), text)])
    lines = text.splitlines()
    for tok in normalise(sub).tokens:
        assert lines[tok.line - 1][tok.col : tok.col + len(tok.text)] == tok.text
    ten = next(t for t in normalise(sub).tokens if t.kind == "NUM")
    assert (ten.line, ten.text) == (2, "10")


def test_multi_file_submission_keeps_file_index():
    sub = Submission(
        "s",
        Language.PYTHON,
        [SourceFile(Path("a.py"), "x = 1\n"), SourceFile(Path("b.py"), "y = 2\n")],
    )
    norm = normalise(sub)
    assert [t.file_index for t in norm.tokens] == [0, 0, 0, 1, 1, 1]
    assert len(norm.trees) == 2
