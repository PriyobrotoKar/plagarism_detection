# Datasets

`data/raw/` and `data/processed/` are git-ignored. Download with `scripts/download_datasets.py <name>`
(nothing is fetched unless a dataset is named), then build pairs with `scripts/build_dataset.py`.

| Dataset | Language | Use | Source / licence |
|---|---|---|---|
| IR-Plag (Karnalim et al. 2019) | Java | annotated plagiarism L1–L6, independent solutions (hard negatives) | github.com/oscarkarnalim/sourcecodeplagiarismdataset, Apache-2.0, ~370 KB |
| POJ-104 (Mou et al. 2016) | C/C++ | 104 problems × 500 independent solutions: originals to obfuscate, hard negatives | Google Drive link in CodeXGLUE `Clone-detection-POJ-104` |
| BigCloneBench (CodeXGLUE form) | Java | functional clones, official splits kept | github.com/microsoft/CodeXGLUE, MIT, ~48 MB |
| SOCO (FIRE 2014) | C, Java | plagiarism benchmark | on request from the organisers; place in `data/raw/soco/` (loader pending) |
| Departmental submissions | all | real cases | anonymise first with `scripts/anonymise_submissions.py`; never leaves the department |

## Records (`data/processed/*.jsonl`)
- `programs.jsonl` — `Program(id, problem_id, language, source, dataset, family_id, author, transforms, meta)`.
  `family_id` is the original a program was derived from (itself for originals).
- `pairs.jsonl` — `Pair(a, b, label, kind, problem_a, problem_b, split, transforms, level)`;
  kinds: `obfuscated`, `plagiarised` (label 1), `hard_negative`, `easy_negative` (label 0).
- `bigclonebench_{programs,pairs}.jsonl` — kept separate (no problem ids; official splits).

## Splits
By problem, 70:15:15, separately for each dataset (`codeplag.data.split_problems_by_dataset`, seeded),
so a small dataset such as IR-Plag (7 problems → 5/1/1) still reaches val and test. An original and all its variants share a
problem and so a split; every pair lies inside one split.

## Note on POJ-104
This release has its `#include` lines stripped, so programs do not compile as distributed. Sources are
kept unchanged; for behaviour verification only, `POJ104_PRELUDE` (standard C or C++ headers, plus
`using namespace std;`) is prepended to both original and variant. Language: C++ if the program uses
`cin`/`cout`/namespaces or parses only as C++, otherwise C (52,000 programs: 33,408 C, 18,592 C++).
Many programs read uninitialised memory or out of bounds on unexpected input; the verifier zero-inits
locals and skips inputs on which the original is nondeterministic, but a few such variants still
fail verification and are discarded.

## Note on IR-Plag
The README warns that non-plagiarised submissions 13 and 15 are alike in cases 02, 03, 04, 06, 07; the
loader excludes submission 15 in those cases by default (`exclude_suspect=True`).
