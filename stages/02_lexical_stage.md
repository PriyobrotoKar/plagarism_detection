# Stage 02 — Stage 1: Lexical Fingerprinting & Candidate Generation (`codeplag.lexical`)

## Goal
Cheap, high-recall filter that shortlists suspicious pairs. Implements report §"Stage 1" and objective **O2**
(candidate recall ≥ 99 %).

## Dependencies
Stage 01. Libraries: `numpy`, `datasketch`.

## Tasks
- [ ] **Rolling hash** over token k-grams (Karp–Rabin on token ids), 64-bit.
- [ ] **Winnowing** (Algorithm "Winnowing fingerprint selection"): window `w`, rightmost minimum on ties,
  emit `(hash, position)`; default `k=20` (tune 15–25), `w=6` (tune 4–8).
- [ ] **Inverted index** fingerprint → set of submissions; document frequency `df(f)`.
- [ ] **IDF weights**: `idf(f) = log((n+1)/(df(f)+1))`.
- [ ] **Similarities**: IDF-weighted Jaccard `S_lex(a,b)`, asymmetric containment `C(a→b)`, `C(b→a)`,
  raw unweighted Jaccard.
- [ ] **Template fingerprint removal** (used by Stage 01 template step).
- [ ] **Intra-cohort mode** (n ≤ 500): exact all-pairs via inverted index; pass top pairs by
  `max(S_lex, C)` plus every pair above a low threshold.
- [ ] **Archive mode**: MinHash signature (b×r), LSH banding; candidate probability `1-(1-J^r)^b`;
  helper to choose b, r so the threshold `(1/b)^(1/r)` sits below the least-similar known plagiarised pair.
- [ ] Persistent archive index (save/load).

## Files produced
`src/codeplag/lexical/{hashing,winnow,index,similarity,lsh,candidates}.py`, `tests/lexical/*`

## Acceptance criteria
- Unit test of the winnowing guarantee: any shared run of length ≥ `w+k-1` yields ≥ 1 common fingerprint.
- Renamed copy (Stage 01 example) scores `S_lex ≈ 1.0`; unrelated programs ≈ 0.
- On a synthetic cohort, candidate recall ≥ 99 % with a reduction ratio reported.
