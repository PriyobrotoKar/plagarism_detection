# Stage 03 — Obfuscation Toolkit & Dataset Preparation (`codeplag.obfuscate`, `data/`)

## Goal
Produce labelled training/validation/test pairs for every language and disguise type. Implements report
§"Data Acquisition and Dataset Preparation".

## Dependencies
Stage 01 (Tree-sitter ASTs). Can run in parallel with Stages 04/05.

## Tasks
### Public benchmarks (`scripts/download_*.py`, `codeplag/data/`)
- [ ] IR-Plag (Java, levels L1–L6 + non-plagiarised)
- [ ] SOCO (FIRE 2014, C & Java)
- [ ] BigCloneBench in CodeXGLUE pairwise form
- [ ] POJ-104 (C/C++, 104 problems × 500) — hard negatives
- [ ] Uniform loader → `Problem`, `Program`, `Pair(label, source, transforms)` records (Parquet/JSONL)

### Obfuscation transformations (AST-based, Tree-sitter)
| ID | Transformation | Clone type |
|----|----------------|-----------|
| T1 | Reformat / change comments | 1 |
| T2 | Rename identifiers | 2 |
| T3 | Change literals and types | 2 |
| T4 | Reorder independent statements | 3 |
| T5 | Reorder functions / methods | 3 |
| T6 | Insert dead or redundant code | 3 |
| T7 | Split / merge functions | 3 |
| T8 | Replace loop construct (for ↔ while) | 4 |
| T9 | Replace conditional construct (if-else ↔ switch / ternary) | 4 |
| T10 | Equivalent expressions (`i++` → `i += 1`) | 4 |
| T11 | LLM paraphrase (**public benchmark code only**) | 4 |

- [ ] Implement T1–T10 for Python first, then Java, C, C++.
- [ ] T11 LLM paraphrase script (only on public data — report §Privacy).
- [ ] Random composition of 1–5 transforms; label each variant with the transform list.
- [ ] **Behaviour verification**: compile/run the variant against the original's test cases; discard failures.

### Departmental data
- [ ] Anonymisation script: strip names, roll numbers, e-mails, name-bearing comments; random IDs.

### Pairs & splits
- [ ] Positives: (original, variant), IR-Plag/SOCO plagiarised, instructor-confirmed cases.
- [ ] Hard negatives: independent solutions to the same problem (POJ-104, IR-Plag).
- [ ] Easy negatives: different problems.
- [ ] **Split by problem**, 70:15:15; original and its variants always in the same split.

## Files produced
`src/codeplag/obfuscate/{base,transforms/*,compose,verify}.py`, `scripts/build_dataset.py`,
`data/processed/{train,val,test}.parquet`, `data/README.md` (dataset card)

## Acceptance criteria
- Each transform has a unit test showing input → output and that the output still parses.
- ≥ 95 % of generated variants pass behaviour verification where tests exist.
- No problem id overlaps between splits (asserted by a test).
