# Stage 08 — End-to-End Pipeline & CLI (`codeplag.pipeline`, `codeplag.cli`)

## Goal
Wire all stages into the online **detection phase** (report Fig. "Detection flowchart") and expose it on
the command line. Objective **O8** (CLI part).

## Dependencies
Stages 01, 02, 04, 05, 06, 07.

## Tasks
- [x] `Pipeline.run(submissions, lang, template=None, archive=None) -> AnalysisResult`
  1. parse/normalise/template removal → 2. lexical candidates → 3. structural on candidates →
  4. semantic on candidates → 5. fusion → 6. clustering → 7. report.
- [x] Stage toggles (e.g. `--no-semantic` for CPU-only fast mode) and progress bars.
- [x] CLI (report example):
  ```
  codeplag analyze submissions.zip --lang java --template starter/ --archive archive/ --out report/
  ```
- [x] Extra commands: `codeplag index-archive`, `codeplag compare a.py b.py`, `codeplag obfuscate`.
- [x] Runtime logging per stage (for Experiment "Runtime").

## Files produced
`src/codeplag/pipeline.py`, `src/codeplag/cli.py`, `tests/test_pipeline_e2e.py`

## Acceptance criteria
- End-to-end test on a small mixed cohort produces `report/index.html` and `report/results.json`.
- 300 submissions analysed on a 4-core laptop in minutes (semantic on CPU).

## Implementation notes
* `Pipeline(config, semantic=True, encoder=None, encoder_path=None, fusion_dir=models/fusion,
  embedding_cache=None, explain_top=200, log=print).run(submissions, template=None, archive=None)` →
  `AnalysisResult(report, cohort, candidates, clusters, lexical, timings)`; `.write(out, html=True)`
  writes `results.json` and the HTML report. The language comes from the submissions (detected per file
  or forced by `--lang`) rather than a separate argument.
* Stage order: preprocess (+ template removal) → lexical candidates → structural on candidates →
  semantic on candidates (if enabled) → context features → fusion (+ SHAP for the top 200) →
  clustering → archive search → report. Per-stage wall time goes into `report.timings` (Exp 5), and
  progress lines go to `log` (the API uses this to update its progress bar).
* Archive matches are found by MinHash LSH against `ArchiveIndex` and scored lexically only (the
  archive holds no code), reported separately from in-cohort pairs.
* Models: the fine-tuned encoder in `models/unixcoder-codeplag` if present (else pre-trained
  UniXcoder), the fusion bundle in `models/fusion` if present (else the uncalibrated heuristic, which
  the report labels as such). `CODEPLAG_MODELS_DIR` moves both.
* CLI (`typer`): `analyze`, `compare` (`--json`), `index-archive` (`--prefix`), `obfuscate`
  (`--transforms --count --seed --check`), `version`.
* macOS: torch and XGBoost bundle different OpenMP runtimes; loading both deadlocks. `codeplag/__init__`
  sets `OMP_NUM_THREADS=1` on macOS (overridable) — found when the API test suite hung.

## Results
* `tests/test_pipeline_e2e.py`: mixed C/Python cohort → `results.json` + `index.html`; the planted
  copy is the top flagged pair; `compare --json`; archive round trip.
* Run time: see `experiments/results/exp5_runtime.csv` (Stage 11).
