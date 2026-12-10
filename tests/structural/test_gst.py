import random
import time
from pathlib import Path

import pytest

from codeplag.lexical.hashing import token_id
from codeplag.preprocess import normalise
from codeplag.structural import greedy_string_tiling, gst_features, token_span_to_lines
from codeplag.types import Language, SourceFile, Submission, Token


def test_swapped_halves_fully_tiled():
    a = list(range(1, 13))
    b = a[6:] + [99] + a[:6]
    tiles = greedy_string_tiling(a, b, min_match=3, initial_search=4)
    assert sorted((t.a_start, t.b_start, t.length) for t in tiles) == [(0, 7, 6), (6, 0, 6)]
    assert gst_features(tiles, len(a), len(b))["struct_gst"] == pytest.approx(24 / 25)


def test_matches_shorter_than_min_match_ignored():
    a = [1, 2, 3, 4, 50, 60, 70]
    b = [1, 2, 3, 4, 80, 90, 95]
    assert greedy_string_tiling(a, b, min_match=5) == []
    assert len(greedy_string_tiling(a, b, min_match=4, initial_search=4)) == 1


def test_longest_match_wins_and_tiles_do_not_overlap():
    # b contains a long copy of a[0:30] and a short copy of a[0:10]; the long one must be tiled.
    rng = random.Random(0)
    a = [rng.randrange(10**6) for _ in range(40)]
    b = a[:10] + [rng.randrange(10**6) for _ in range(5)] + a[:30]
    tiles = greedy_string_tiling(a, b, min_match=9, initial_search=8)
    assert tiles[0].length == 30 and tiles[0].b_start == 15
    covered = [i for t in tiles for i in range(t.a_start, t.a_start + t.length)]
    assert len(covered) == len(set(covered))


def test_identical_sequences_score_one():
    seq = list(range(500))
    f = gst_features(greedy_string_tiling(seq, seq), 500, 500)
    assert f["struct_gst"] == 1.0 and f["struct_gst_tiles"] == 1 and f["struct_gst_longest_tile"] == 500


def test_gst_speed_on_real_1000_token_programs():
    """Acceptance: GST on two 1,000-token files in < 100 ms (repetitive real code, many hash hits)."""
    import sysconfig

    lib = Path(sysconfig.get_paths()["stdlib"])
    kinds = []
    for name in ("argparse.py", "textwrap.py"):
        sub = Submission(name, Language.PYTHON, [SourceFile(Path(name), (lib / name).read_text())])
        kinds.append([token_id(t.kind) for t in normalise(sub).tokens][:1000])
    a, b = kinds
    variant = a[500:] + b[:100] + a[:500]  # reordered copy with foreign code in between
    for x, y in [(a, b), (a, variant)]:
        start = time.perf_counter()
        greedy_string_tiling(x, y)
        assert time.perf_counter() - start < 0.1


def test_token_span_to_lines_per_file():
    toks = [Token("ID", "x", 0, 3, 0), Token("=", "=", 0, 3, 2), Token("NUM", "1", 0, 4, 0), Token("ID", "y", 1, 7, 0)]
    assert token_span_to_lines(toks, 0, 4) == [(0, 3, 4), (1, 7, 7)]
    assert token_span_to_lines(toks, 1, 1) == [(0, 3, 3)]
