# Stage 08 — End-to-End Pipeline & CLI (`codeplag.pipeline`, `codeplag.cli`)

## Goal
Wire all stages into the online **detection phase** (report Fig. "Detection flowchart") and expose it on
the command line. Objective **O8** (CLI part).

## Dependencies
Stages 01, 02, 04, 05, 06, 07.

## Tasks
- [ ] `Pipeline.run(submissions, lang, template=None, archive=None) -> AnalysisResult`
  1. parse/normalise/template removal → 2. lexical candidates → 3. structural on candidates →
  4. semantic on candidates → 5. fusion → 6. clustering → 7. report.
- [ ] Stage toggles (e.g. `--no-semantic` for CPU-only fast mode) and progress bars.
- [ ] CLI (report example):
  ```
  codeplag analyze submissions.zip --lang java --template starter/ --archive archive/ --out report/
  ```
- [ ] Extra commands: `codeplag index-archive`, `codeplag compare a.py b.py`, `codeplag obfuscate`.
- [ ] Runtime logging per stage (for Experiment "Runtime").

## Files produced
`src/codeplag/pipeline.py`, `src/codeplag/cli.py`, `tests/test_pipeline_e2e.py`

## Acceptance criteria
- End-to-end test on a small mixed cohort produces `report/index.html` and `report/results.json`.
- 300 submissions analysed on a 4-core laptop in minutes (semantic on CPU).
