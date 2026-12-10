"""Greedy String Tiling with Running-Karp-Rabin matching (Wise 1996; report §Greedy String Tiling).

GST repeatedly finds the longest common runs of *unmarked* tokens (length >= L_min), records them as
tiles and marks their tokens, until nothing long enough is left. Tiles may appear in any order in the
two sequences, so GST is robust to reordered functions and blocks (T4, T5).

    S_gst(A, B) = 2 * sum(|tile|) / (|A| + |B|)

RKR-GST loop (search length s):
  * scan: Karp-Rabin hash every unmarked length-s window of B; look up every unmarked length-s window
    of A, verify, and extend each hit as far as both sequences stay equal and unmarked.
  * if the longest extension is more than 2s, restart the scan with s = that length (long copies are
    found in few passes); otherwise mark the matches (longest first, skipping occluded ones) and
    reduce s, down to L_min.
"""

from __future__ import annotations

from dataclasses import dataclass

from codeplag.lexical.hashing import BASE, MOD

from codeplag.types import Match, NormalisedSubmission, Token


@dataclass(frozen=True)
class Tile:
    a_start: int
    b_start: int
    length: int


def _windows(seq: list[int], marked: bytearray, s: int):
    """Yield (start, hash) of every window of length s that contains no marked token."""
    n = len(seq)
    if n < s:
        return
    top = pow(BASE, s - 1, MOD)
    i = 0
    while i <= n - s:
        # Skip past marked tokens; (re)start a rolling hash at the first clean window.
        j = i
        end = i + s
        while j < end:
            if marked[j]:
                i = j + 1
                break
            j += 1
        else:
            h = 0
            for v in seq[i:end]:
                h = (h * BASE + v) % MOD
            yield i, h
            k = end
            while k < n and not marked[k]:
                h = ((h - seq[k - s] * top) * BASE + seq[k]) % MOD
                yield k - s + 1, h
                k += 1
            i = k + 1


def greedy_string_tiling(a: list[int], b: list[int], min_match: int = 9, initial_search: int = 20) -> list[Tile]:
    """Return non-overlapping tiles covering common runs of length >= min_match."""
    if min(len(a), len(b)) < min_match:
        return []
    marked_a = bytearray(len(a))
    marked_b = bytearray(len(b))
    tiles: list[Tile] = []
    s = max(initial_search, min_match)

    while True:
        # --- scan pattern -------------------------------------------------------------------
        table: dict[int, list[int]] = {}
        for start, h in _windows(b, marked_b, s):
            table.setdefault(h, []).append(start)
        matches: list[tuple[int, int, int]] = []
        longest = 0
        restart = False
        for p, h in _windows(a, marked_a, s):
            for t in table.get(h, ()):
                if a[p : p + s] != b[t : t + s]:
                    continue  # hash collision
                k = s
                while (
                    p + k < len(a)
                    and t + k < len(b)
                    and a[p + k] == b[t + k]
                    and not marked_a[p + k]
                    and not marked_b[t + k]
                ):
                    k += 1
                if k > 2 * s:
                    s = k
                    restart = True
                    break
                matches.append((k, p, t))
                longest = max(longest, k)
            if restart:
                break
        if restart:
            continue

        # --- mark strings: longest first, skip matches occluded by an earlier tile ------------
        matches.sort(key=lambda m: (-m[0], m[1], m[2]))
        for length, p, t in matches:
            if any(marked_a[p : p + length]) or any(marked_b[t : t + length]):
                continue
            marked_a[p : p + length] = b"\x01" * length
            marked_b[t : t + length] = b"\x01" * length
            tiles.append(Tile(p, t, length))

        if s > 2 * min_match:
            s //= 2
        elif s > min_match:
            s = min_match
        else:
            break
    return tiles


def gst_features(tiles: list[Tile], len_a: int, len_b: int) -> dict[str, float]:
    covered = sum(t.length for t in tiles)
    total = len_a + len_b
    return {
        "struct_gst": 2 * covered / total if total else 0.0,
        "struct_gst_longest_tile": float(max((t.length for t in tiles), default=0)),
        "struct_gst_tiles": float(len(tiles)),
    }


def tiles_to_matches(tiles: list[Tile]) -> list[Match]:
    return [Match(t.a_start, t.b_start, t.length, source="gst") for t in sorted(tiles, key=lambda t: t.a_start)]


def token_span_to_lines(tokens: list[Token], start: int, length: int) -> list[tuple[int, int, int]]:
    """Map a token span to source lines: [(file_index, first_line, last_line), ...] (one per file)."""
    spans: list[tuple[int, int, int]] = []
    for tok in tokens[start : start + length]:
        if spans and spans[-1][0] == tok.file_index:
            f, first, last = spans[-1]
            spans[-1] = (f, min(first, tok.line), max(last, tok.line))
        else:
            spans.append((tok.file_index, tok.line, tok.line))
    return spans


def match_lines(a: NormalisedSubmission, b: NormalisedSubmission, match: Match) -> tuple[list, list]:
    """Source line ranges of a GST tile in both original submissions (for evidence reports)."""
    return (
        token_span_to_lines(a.tokens, match.a_start, match.length),
        token_span_to_lines(b.tokens, match.b_start, match.length),
    )
