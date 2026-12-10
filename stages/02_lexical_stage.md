# Stage 02 — Stage 1: Lexical Fingerprinting & Candidate Generation (`codeplag.lexical`)

## Goal
Cheap, high-recall filter that shortlists suspicious pairs. Implements report §"Stage 1" and objective **O2**
(candidate recall ≥ 99 %).

## Dependencies
Stage 01. Libraries: `numpy`, `datasketch`.

## Tasks
- [x] **Rolling hash** over token k-grams (Karp–Rabin on token ids), 64-bit.
- [x] **Winnowing** (Algorithm "Winnowing fingerprint selection"): window `w`, rightmost minimum on ties,
  emit `(hash, position)`; default `k=20` (tune 15–25), `w=6` (tune 4–8).
- [x] **Inverted index** fingerprint → set of submissions; document frequency `df(f)`.
- [x] **IDF weights**: `idf(f) = log((n+1)/(df(f)+1))`.
- [x] **Similarities**: IDF-weighted Jaccard `S_lex(a,b)`, asymmetric containment `C(a→b)`, `C(b→a)`,
  raw unweighted Jaccard.
- [x] **Template fingerprint removal** (used by Stage 01 template step).
- [x] **Intra-cohort mode** (n ≤ 500): exact all-pairs via inverted index; pass top pairs by
  `max(S_lex, C)` plus every pair above a low threshold.
- [x] **Archive mode**: MinHash signature (b×r), LSH banding; candidate probability `1-(1-J^r)^b`;
  helper to choose b, r so the threshold `(1/b)^(1/r)` sits below the least-similar known plagiarised pair.
- [x] Persistent archive index (save/load).

## Implementation notes
- **Small cohorts:** with the report's IDF formula, two documents give every shared fingerprint
  `idf = log(3/3) = 0`, so every pair would score 0. Below `min_docs_for_idf = 10` documents all weights
  are 1 (plain Jaccard). `compare_pair` (two files) always uses plain Jaccard.
- **Short programs:** a document with fewer than `w` k-grams keeps one fingerprint (its minimum hash),
  so it is not invisible. Documents shorter than `k` tokens still get none.
- **Stable hashes:** token ids come from BLAKE2b, never Python's randomised `hash()`, so a saved archive
  index works across runs and machines. A test pins the hash of `ID`.
- **Template:** Stage 01 already removes template tokens; Stage 1 additionally drops any fingerprint
  that also occurs in the template.
- **Archive LSH:** MinHash estimates plain Jaccard, so LSH only shortlists; each archive hit is then
  scored exactly with IDF weights computed over the archive. `choose_bands_rows` picks the (b, r) with
  the most rows per band that still reaches the target recall at the least similar known plagiarised pair.
- **Archive file format:** pickle. Only load archive files you created.

## Results (scripts/benchmark_stage1.py, Python 3.12.8, Apple Silicon)
Honest submissions are Python standard-library modules; 40 plagiarised copies are disguised by dead-code
insertion (every ~4 statements), function reordering, both, or copying half a file into other code.

| Measure | Value |
|---|---|
| Submissions / pairs | 169 / 14,196 |
| Candidate recall (planted pairs) | **100 %** (40/40) |
| Candidates / reduction ratio | 52 / **99.6 %** |
| Preprocessing time (90,938 lines) | 0.9 s |
| Lexical stage time | 0.35 s |

Mean candidate score by disguise: reorder 0.91, partial copy 0.50, dead code 0.45, dead code + reorder
0.39. As the report predicts, dead-code insertion hurts the lexical score most; Stage 2 (AST hashing)
is designed to cover it. The few unplanted pairs ranked highly are real near-duplicates inside the
standard library (bz2/lzma, chunk/wave, imghdr/sndhdr).

## Files produced
`src/codeplag/lexical/{hashing,winnow,index,similarity,lsh,candidates}.py`,
`src/codeplag/eval/synthetic.py` (synthetic cohort), `scripts/benchmark_stage1.py`,
`tests/lexical/{test_winnow,test_similarity,test_candidates}.py`

## Acceptance criteria (all met: 16 Stage 02 tests pass)
- Unit test of the winnowing guarantee: any shared run of length ≥ `w+k-1` yields ≥ 1 common fingerprint.
- Renamed copy (Stage 01 example) scores `S_lex ≈ 1.0`; unrelated programs ≈ 0.
- On a synthetic cohort, candidate recall ≥ 99 % with a reduction ratio reported.
