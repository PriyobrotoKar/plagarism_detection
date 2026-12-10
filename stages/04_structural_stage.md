# Stage 04 — Stage 2: Structural Similarity (`codeplag.structural`)

## Goal
Score candidate pairs with order-insensitive, rename-insensitive structural measures and produce aligned
matching regions for explanation. Implements report §"Stage 2" and objective **O3**.

## Dependencies
Stage 01 (tokens + ASTs), Stage 02 (candidates).

## Tasks
- [ ] **Greedy String Tiling** with Running-Karp-Rabin (RKR) hashing, min match length `L_min` (default 9).
- [ ] `S_gst = 2·Σ|tile| / (|A|+|B|)`; extra features: longest tile length, number of tiles.
- [ ] Map tiles back to source line ranges (via Stage 01 position map) → `Match(a_lines, b_lines)`.
- [ ] **AST subtree hashing**: bottom-up hash of node *types* only, subtrees of height ≥ `h_min` (default 3);
  sorted child hashes for commutative constructs (e.g. `+`, `*`, `==`, `&&`), ordered otherwise.
- [ ] Multiset Dice `S_ast = 2|M(a)∩M(b)| / (|M(a)|+|M(b)|)`; exclude template subtrees.
- [ ] **Control-flow skeleton**: pre-order sequence of loop/branch/call/return nodes; normalised edit distance similarity.
- [ ] Vectorised/compiled hot loop for GST if needed (numba or Cython) — profile first.

## Files produced
`src/codeplag/structural/{gst,ast_hash,cf_skeleton}.py`, `tests/structural/*`

## Acceptance criteria
- Reordered functions (T5) keep `S_gst` ≥ 0.9.
- Dead-code insertion (T6) degrades `S_ast` noticeably less than `S_gst` (test on synthetic examples).
- GST on two 1,000-token files runs in < 100 ms.
