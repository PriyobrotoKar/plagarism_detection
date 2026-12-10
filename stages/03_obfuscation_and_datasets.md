# Stage 03 — Obfuscation Toolkit & Dataset Preparation (`codeplag.obfuscate`, `data/`)

## Goal
Produce labelled training/validation/test pairs for every language and disguise type. Implements report
§"Data Acquisition and Dataset Preparation".

## Dependencies
Stage 01 (Tree-sitter ASTs). Can run in parallel with Stages 04/05.

## Tasks
### Public benchmarks (`scripts/download_*.py`, `codeplag/data/`)
- [x] IR-Plag (Java, levels L1–L6 + non-plagiarised) — downloaded; 462 programs, 355 plagiarised pairs
- [ ] SOCO (FIRE 2014, C & Java) — not publicly downloadable; stub loader raises `NotImplementedError`
- [x] BigCloneBench in CodeXGLUE pairwise form — downloaded; 9,126 functions, 1,731,860 pairs
- [x] POJ-104 (C/C++, 104 problems × 500) — downloaded; 52,000 programs (33,408 C, 18,592 C++)
- [x] Uniform loader → `Program`, `Pair(label, kind, transforms, level)` records (JSONL)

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

- [x] Implement T1–T10 for Python, Java, C, C++ (T7: split only, merge not implemented).
- [ ] T11 LLM paraphrase script (only on public data — report §Privacy).
- [x] Random composition of 1–5 transforms; label each variant with the transform list.
- [x] **Behaviour verification**: compile/run original and variant on generated inputs; discard failures.

### Departmental data
- [x] Anonymisation script: strip names, roll numbers, e-mails, name-bearing comments; random IDs.

### Pairs & splits
- [x] Positives: (original, variant), IR-Plag plagiarised (SOCO and instructor-confirmed cases when available).
- [x] Hard negatives: independent solutions to the same problem (POJ-104, IR-Plag).
- [x] Easy negatives: different problems.
- [x] **Split by problem**, 70:15:15; original and its variants always in the same split.

## Files produced
`src/codeplag/obfuscate/{base,transforms/*,compose,verify}.py`, `scripts/build_dataset.py`,
`data/processed/{programs,pairs}.jsonl` (split stored per pair), `data/README.md` (dataset card)

## Acceptance criteria
- [x] Each transform has a unit test showing input → output and that the output still parses.
- [x] ≥ 95 % of generated variants pass behaviour verification where tests exist (100 % on the seeds).
- [x] No problem id overlaps between splits (asserted by a test).

## Implementation notes
- **Edits, not regeneration.** Each transform finds sites in the Tree-sitter AST and applies byte-range
  edits to the original text (`obfuscate/base.py`: `Source`, `Edit`, `apply_edits`), so everything it
  does not touch keeps its exact formatting. A transform returns `None` when the program has no site.
- **Conservative by construction.** Renaming (T2) never touches library names, keywords or attribute/
  method positions (`xs.count` stays when a local `count` exists; library-like names such as `count`
  are reserved). Reordering (T4) swaps only adjacent call-free statements with disjoint reads/writes. T5
  in C/C++ inserts prototypes so functions can be shuffled. T8 refuses loops with `continue`, labels or a
  Python loop variable that is reassigned or read after the loop. T9 turns `if == literal` chains into
  `switch` only when no branch contains `break`/`continue`. T10 flips comparisons only when neither
  operand has calls or side effects.
- **T7** moves a function body into a new helper and leaves a one-line wrapper (always correct).
  Extracting arbitrary loop bodies and merging/inlining functions need data-flow analysis: not done.
- **Verification** (`obfuscate/verify.py`): original and variant are compiled (clang for C/C++, javac
  with the file named after the public class) and run on 8 generated stdin inputs (empty, a count
  followed by exactly / more / fewer values, plain lists); stdout and exit code must match. Outcomes:
  `verified`, `failed` (discarded), `unverifiable` (original does not compile or does not run).
- **Seeds**: `tests/fixtures/seeds/{python,c,cpp,java}/` — three stdin programs per language
  (stats, primes, grades) written for this stage.
- **T11 (LLM paraphrase)** is not implemented: it needs an API key and budget; it would run on public
  benchmark code only.
- Records are JSONL rather than Parquet (no pandas/pyarrow dependency yet; easy to convert later).

## Results
- **Per transform on seeds** (12 programs × 3 seeds each): every transform 100 % verified where it
  applied. T4 has no site in `primes.py`; T8 none in `grades.py`/`primes.py`; T9 none in `stats.py`.
- **Composed variants** (`scripts/measure_obfuscation.py --per-seed 15`): 180 variants of 1–5
  transforms, **180/180 verified (100 %)** in C, C++, Java and Python; each transform used 48–62 times.
- **Robustness on real code** (output must still parse):
  - 150 Python stdlib modules × 10 transforms: all compile; no crashes. T8 applies to only 14 (few
    `for i in range(...)` loops whose variable is unused afterwards).
  - 118 JDK `java.util` files × 10 transforms: all parse after fixing T7 (it used to strip only the
    `@java` part of `@java.io.Serial`, breaking 6 files); T7 then parsed on 272/272 of 400 JDK files.
- **Seed dataset** (`scripts/build_dataset.py --seeds-only --variants 2`): 36 programs, 24 verified
  variants, 48 pairs (obfuscated and hard negatives) across 3 problems, one per split.
- **Real data, verifier hardening.** First runs on POJ-104 exposed: `#include` lines stripped from the
  release (fixed by a compile-time prelude, sources unchanged); `verify()` compiling `"c"` strings as
  C++ (now coerces to `Language`); `void main` exit codes being undefined (C/C++ now compare exit codes
  only when the original exits 0); programs printing stack garbage (originals are run twice and
  nondeterministic inputs skipped; locals are zero-initialised with `-ftrivial-auto-var-init=zero`);
  non-UTF-8 output; and one real T7 bug — a recursive C/C++ function's helper called the wrapper
  before it was declared (a prototype is now inserted). Reading the compressed tar in stream order
  cut POJ-104 loading from >10 min to 3 s.
- **Full build** (`scripts/build_dataset.py --variants 2 --max-per-problem 20`, 8 workers, 19 min):
  IR-Plag (107 originals) + POJ-104 (2,080 originals, 20 per problem) → 4,374 variant attempts:
  **3,837 verified, 474 unverifiable, 63 failed (discarded) — 98.4 % of checkable variants verified**.
  Inspected failures were undefined behaviour in the originals (out-of-bounds reads), not transform bugs.
  6,853 programs; 14,198 pairs. Splits are made **per dataset** (`split_problems_by_dataset`), so
  IR-Plag's 7 problems go 5/1/1 and POJ-104's 104 go 73/16/15; no problem is in two splits:

  | split | obfuscated | plagiarised (IR-Plag) | hard neg. | easy neg. |
  |---|---|---|---|---|
  | train | 3,028 | 250 | 3,278 | 3,278 |
  | val | 660 | 54 (9 per level L1–L6) | 714 | 714 |
  | test | 623 | 51 (8–9 per level) | 674 | 674 |

  (A first build split all 111 problems together and left val with no IR-Plag problem, so no
  human-made plagiarism for threshold tuning.) `--reuse` rebuilds splits and pairs from an existing
  `programs.jsonl` in 0.2 s instead of re-generating variants (19 min).
- **Not yet done**: SOCO (not public), T11.
