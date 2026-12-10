# Stage 01 — Preprocessing & Normalisation (`codeplag.preprocess`)

## Goal
Turn every submission / template / archive file into a **normalised abstract token stream** plus a
parsed AST, with a mapping from each abstract token back to its original line/column (needed for
evidence reports). Implements report §"Preprocessing and Normalisation" and objective **O1**.

## Dependencies
Stage 00. Libraries: `tree-sitter`, `tree-sitter-{c,cpp,java,python}`.

## Tasks
- [x] **Submission loading** (`loader.py`): accept a directory or ZIP, flat or one-folder-per-student;
  multi-file submissions concatenated in sorted file order; record file offsets.
- [x] **Language detection** from extension, overridable by `--lang`.
- [x] **Parsing** (`parser.py`): Tree-sitter parse per language; keep `ERROR` nodes (error-tolerant), count them.
- [x] **Language adapters** (`adapters/{c,cpp,java,python}.py`): map grammar node types to the common
  abstract vocabulary:
  - identifiers → `ID`, numeric literals → `NUM`, string/char literals → `STR`
  - keep keywords, operators, punctuation
  - keep well-known library calls as distinct tokens (`printf`, `scanf`, `System.out.println`, `len`, `print`, `cout`, …)
- [x] **Comment & layout removal** — drop comment nodes, discard whitespace (kills Type-1 differences).
- [x] **Position mapping** — each `Token(kind, text, file, line, col)` keeps origin.
- [x] **Template removal** — preprocess template T the same way; remove from each submission the token
  ranges covered by winnowing fingerprints that also occur in T (hook provided by Stage 02), and mark AST
  subtrees whose hash matches T's subtrees (hook for Stage 04). Record fraction removed (fusion feature).
- [x] **Trivial-submission filter** — flag submissions under `min_tokens` (default 50) instead of comparing them.
- [ ] Caching of normalised results (hash of file content → pickle/JSON). **Deferred:** 300 submissions ×
  1,789 lines preprocess in ~3.7 s, so caching is not needed yet. Tree-sitter trees are not picklable,
  so a cache would store tokens only and re-parse when Stage 2 needs the AST.

## Implementation notes
- Template removal drops every submission token covered by a k-gram (`template_k = 12`) that also appears
  in the template. This uses all template k-grams instead of only winnowed fingerprints, so it removes
  at least as much as the report's fingerprint version and does not depend on Stage 02. Template parse
  trees are kept on `Cohort.template` for the AST-subtree part in Stage 04.
- Library names are kept verbatim only in call/member positions (`print(...)`, `math.sqrt`,
  `System.out.println`), or anywhere for a few fixed names (`cout`, `endl`, `NULL`, `stdin`). A plain
  variable called `max` still becomes `ID`.
- Python docstrings (standalone string statements) are treated as comments and removed.
- A cohort with a single top-level folder is treated as a ZIP wrapper and unwrapped.

## Files produced
`src/codeplag/preprocess/{__init__,loader,parser,normalise,template}.py`,
`src/codeplag/preprocess/adapters/{base,c,cpp,java,python}.py`,
`tests/preprocess/{test_normalise,test_loader,test_template}.py`

## Acceptance criteria (all met: 25 Stage 01 tests pass)
- The two Python snippets in report Fig. "Token abstraction" (`total(arr)` vs `compute_sum(values)`)
  yield the **identical** token stream `def ID ( ID ) : ID = NUM for ID in ID : ID += ID return ID`.
- Equivalent tests for C, C++ and Java renamed/reformatted pairs.
- A file with a syntax error still produces tokens.
- Every token maps back to the correct source line.
