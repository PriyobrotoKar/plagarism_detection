# Stage 00 — Project Setup & Scaffolding

## Goal
Create the repository skeleton for the `codeplag` package matching the module layout in the report
(Implementation chapter, "Module Descriptions"), with tooling so every later stage has a place to land.

## Dependencies
None.

## Tasks
- [x] `pyproject.toml` (Python ≥ 3.11, src layout, optional dependency groups: `parse`, `ml`, `semantic`, `api`, `dev`)
- [x] Package skeleton `src/codeplag/` with sub-packages:
  `preprocess`, `lexical`, `structural`, `semantic`, `fusion`, `cluster`, `report`, `obfuscate`, `eval`
- [x] Shared data types (`codeplag/types.py`): `Submission`, `Token`, `NormalisedSubmission`, `PairScore`
- [x] Central configuration object (`codeplag/config.py`) holding all tunable hyper-parameters from the report
  (k, w, LSH b/r, GST L_min, AST h_min, τ, thresholds)
- [x] CLI entry point stub `codeplag` (Typer)
- [x] `tests/` with pytest and a smoke test
- [x] `data/` (git-ignored raw/processed), `models/`, `notebooks/`, `experiments/` folders
- [x] `.gitignore`, `README.md`
- [x] Initialise git repository and first commit
- [ ] Pre-commit with ruff + black (optional)

## Files produced
`pyproject.toml`, `src/codeplag/**`, `tests/test_smoke.py`, `README.md`, `.gitignore`

## Acceptance criteria
- `pip install -e ".[dev]"` succeeds; `pytest` passes; `codeplag --help` prints the command list.
