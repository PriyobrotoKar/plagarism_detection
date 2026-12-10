# Stage 04 — Stage 2: Structural Similarity (`codeplag.structural`)

## Goal
Score candidate pairs with order-insensitive, rename-insensitive structural measures and produce aligned
matching regions for explanation. Implements report §"Stage 2" and objective **O3**.

## Dependencies
Stage 01 (tokens + ASTs), Stage 02 (candidates).

## Tasks
- [x] **Greedy String Tiling** with Running-Karp-Rabin (RKR) hashing, min match length `L_min` (default 9).
- [x] `S_gst = 2·Σ|tile| / (|A|+|B|)`; extra features: longest tile length, number of tiles.
- [x] Map tiles back to source line ranges (via Stage 01 position map) → `Match(a_lines, b_lines)`.
- [x] **AST subtree hashing**: bottom-up hash of node *types* only, subtrees of height ≥ `h_min` (default 3);
  sorted child hashes for commutative constructs (e.g. `+`, `*`, `==`, `&&`), ordered otherwise.
- [x] Multiset Dice `S_ast = 2|M(a)∩M(b)| / (|M(a)|+|M(b)|)`; exclude template subtrees.
- [x] **Control-flow skeleton**: pre-order sequence of loop/branch/call/return nodes; normalised edit distance similarity.
- [x] Vectorised/compiled hot loop for GST if needed — **profiled, not needed:** GST on two real
  1,000-token programs runs in a few milliseconds in pure Python.

## Implementation notes
- **GST** follows Wise's RKR-GST: Karp-Rabin hashes over unmarked windows of length s, matches extended
  as far as possible, a rescan with a larger s when a match exceeds 2s, longest-first marking that skips
  occluded matches, then s halves down to `L_min`.
- **AST hashes** use node types only, including anonymous operator nodes (so `a + b` differs from
  `a - b`). Operands are sorted for commutative operators (`+ * == != && || & | ^ and or`). Comments
  and Python docstrings are skipped. Hashes use BLAKE2b, so they are stable across runs.
- **Matching subtrees for evidence:** `matching_regions` returns maximal shared subtrees with line
  ranges, ready for the Stage 07 report.
- **Skeleton symbols** per language live in the language adapters (`cf_symbols`); `for`, `while`,
  `do`, range-for and comprehensions are all L, so loop replacement (T8) keeps the skeleton.
  Edit distance uses the `rapidfuzz` library (new core dependency).
- **Template subtrees** (from the Stage 01 template trees) are removed from every profile.

## Results (scripts/benchmark_stage2.py, Python 3.12.8)
30 standard-library modules, disguised at the source level with Python's `ast` module. Original and
copy both pass through `ast.unparse`, so only the disguise differs. Mean similarity:

| Disguise | Lexical (raw Jaccard) | GST | AST Dice | CF skeleton |
|---|---|---|---|---|
| Reformat only (raw vs `ast.unparse`) | 0.78 | 0.97 | 0.88 | 1.00 |
| Reorder functions (T5) | 0.80 | **0.99** | **1.00** | 0.71 |
| Dead code every 4 statements (T6) | 0.56 | 0.96 | 0.91 | 0.93 |
| Dead code every 2 statements | 0.21 | 0.87 | 0.78 | 0.82 |
| Dead code after every statement | 0.03 | 0.61 | 0.55 | 0.61 |

**Finding on the report's T6 hypothesis.** The report expects S_ast to degrade "much more gracefully
than token-run measures" under insertion. That holds against winnowing (S_lex collapses to 0.03) but
**not against GST**, which stays slightly ahead of AST Dice at every density. Two reasons, measured
at one insertion per statement: each insertion changes the hash of its enclosing block and all
ancestors (only 68 % of the original subtrees survive), and the inserted statements add their own
subtrees (the copy has 1.48x as many), which inflates the Dice denominator. A one-directional
"share of the original's subtrees kept" measure would score 0.68 instead of 0.55. It is not added,
to stay with the report's feature set; it is a candidate extra fusion feature if Stage 06 needs one.

## Files produced
`src/codeplag/structural/{gst,ast_hash,cf_skeleton,score}.py`, adapter `binary_types` / `cf_symbols`,
source-level disguises in `src/codeplag/eval/synthetic.py`, `scripts/benchmark_stage2.py`,
`tests/structural/{test_gst,test_ast_and_skeleton,test_disguises}.py`

## Acceptance criteria (17 Stage 04 tests pass)
- Reordered functions (T5) keep `S_gst` ≥ 0.9.
- ~~Dead-code insertion (T6) degrades `S_ast` noticeably less than `S_gst`~~ — **not met; see Finding
  above.** Replaced by what the data supports: under dead code, both structural measures stay far
  above the lexical score (tested).
- GST on two 1,000-token files runs in < 100 ms.
