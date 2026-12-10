# Stage 01 — Preprocessing & Normalisation (`codeplag.preprocess`)

## Goal
Turn every submission / template / archive file into a **normalised abstract token stream** plus a
parsed AST, with a mapping from each abstract token back to its original line/column (needed for
evidence reports). Implements report §"Preprocessing and Normalisation" and objective **O1**.

## Dependencies
Stage 00. Libraries: `tree-sitter`, `tree-sitter-{c,cpp,java,python}`.

## Tasks
- [ ] **Submission loading** (`loader.py`): accept a directory or ZIP, flat or one-folder-per-student;
  multi-file submissions concatenated in sorted file order; record file offsets.
- [ ] **Language detection** from extension, overridable by `--lang`.
- [ ] **Parsing** (`parser.py`): Tree-sitter parse per language; keep `ERROR` nodes (error-tolerant), count them.
- [ ] **Language adapters** (`adapters/{c,cpp,java,python}.py`): map grammar node types to the common
  abstract vocabulary:
  - identifiers → `ID`, numeric literals → `NUM`, string/char literals → `STR`
  - keep keywords, operators, punctuation
  - keep well-known library calls as distinct tokens (`printf`, `scanf`, `System.out.println`, `len`, `print`, `cout`, …)
- [ ] **Comment & layout removal** — drop comment nodes, discard whitespace (kills Type-1 differences).
- [ ] **Position mapping** — each `Token(kind, text, file, line, col)` keeps origin.
- [ ] **Template removal** — preprocess template T the same way; remove from each submission the token
  ranges covered by winnowing fingerprints that also occur in T (hook provided by Stage 02), and mark AST
  subtrees whose hash matches T's subtrees (hook for Stage 04). Record fraction removed (fusion feature).
- [ ] **Trivial-submission filter** — flag submissions under `min_tokens` (default 50) instead of comparing them.
- [ ] Caching of normalised results (hash of file content → pickle/JSON).

## Files produced
`src/codeplag/preprocess/{loader,parser,normalise,template}.py`, `adapters/*.py`,
`tests/preprocess/test_normalise.py`

## Acceptance criteria
- The two Python snippets in report Fig. "Token abstraction" (`total(arr)` vs `compute_sum(values)`)
  yield the **identical** token stream `def ID ( ID ) : ID = NUM for ID in ID : ID += ID return ID`.
- Equivalent tests for C, C++ and Java renamed/reformatted pairs.
- A file with a syntax error still produces tokens.
- Every token maps back to the correct source line.
