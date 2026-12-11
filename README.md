# codeplag — Hybrid Source-Code Plagiarism Detection

Final-year project (CSE-AIML). A multi-stage detector for programming assignments that combines
**lexical** (winnowing + MinHash LSH), **structural** (Greedy String Tiling + AST subtree hashing) and
**semantic** (contrastively fine-tuned UniXcoder) evidence, fused by a calibrated XGBoost classifier,
with collusion clustering and side-by-side evidence reports.

The build plan lives in [`stages/`](stages/README.md).

## Results (held-out test split, 2,022 pairs)

| system | precision | recall | F1 | ROC-AUC | recall @ 1% FPR | same-problem independent pairs flagged |
|---|---|---|---|---|---|---|
| **codeplag (hybrid fusion)** | **0.980** | 0.961 | **0.971** | **0.999** | **0.961** | **1.9%** |
| score average of the four signals | 0.944 | 0.991 | 0.967 | 0.998 | 0.936 | 5.9% |
| winnowing only (MOSS-style) | 0.921 | 0.938 | 0.929 | 0.986 | 0.825 | 7.7% |
| GST only (JPlag-style) | 0.887 | 0.993 | 0.937 | 0.994 | 0.818 | 12.6% |
| Dolos 2.10 (published tool) | 0.895 | 0.973 | 0.932 | 0.991 | 0.755 | 11.3% |
| JPlag 6.3 (published tool, default) | 0.864 | 0.878 | 0.871 | 0.928 | 0.574 | 12.9% |

Contrastive fine-tuning of UniXcoder cuts the encoder's false-positive rate on independent solutions of the
same problem from 59% to 4.7% (at 90% recall). With five obfuscations composed, recall at 1% FPR stays at
0.956 (winnowing: 0.644). 300 submissions are analysed in 1 minute on an Apple M2 GPU or 2.7 minutes on 4
CPU cores. Full tables, limitations (IR-Plag Level 6, BigCloneBench) and figures:
[`stages/11_evaluation.md`](stages/11_evaluation.md), [`experiments/`](experiments/README.md).

![Dashboard: new analysis](docs/screenshots/new_analysis.jpg)

![Dashboard: pair evidence](docs/screenshots/pair_evidence.jpg)

Scores are **evidence for an instructor's review, not verdicts**.

## Documentation

* [Usage](docs/usage.md): install, CLI, dashboard, API reference, Docker
* [Reproducing the models and experiments](docs/reproduce.md)
* [Model card](docs/model_card.md) · [Dataset card](data/README.md) · [Privacy](docs/privacy.md)
* [Build plan and per-stage notes](stages/README.md)

## Quick start

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[parse,ml,semantic]"
codeplag analyze submissions.zip --out report/     # then open report/index.html
codeplag compare a.c b.c
```

Trained models go in `models/` (see [usage](docs/usage.md#install)); without them the tool runs with the
pre-trained encoder and an uncalibrated score average, and says so in every report.

Web dashboard: `docker compose up --build` → http://localhost:8080 (set `CODEPLAG_API_TOKENS` in `.env`).

## Layout

```
src/codeplag/
  preprocess/   Tree-sitter parsing, normalisation, template removal      (Stage 01)
  lexical/      winnowing, IDF similarity, MinHash LSH candidates         (Stage 02)
  obfuscate/    T1–T11 obfuscation toolkit                                (Stage 03)
  structural/   GST, AST hashing, control-flow skeletons                  (Stage 04)
  semantic/     UniXcoder encoder, chunking, contrastive fine-tuning      (Stage 05)
  fusion/       features, XGBoost, calibration, SHAP                      (Stage 06)
  cluster/ report/  Louvain collusion groups, HTML/JSON evidence          (Stage 07)
  cli.py        `codeplag` command                                        (Stage 08)
  eval/         metrics, baselines, experiments                           (Stage 11)
  pipeline.py   end-to-end detection                                      (Stage 08)
backend/        FastAPI + SQLAlchemy + Celery service                     (Stage 09)
frontend/       React dashboard (Tailwind CSS v4, shadcn/ui)              (Stage 10)
tests/  scripts/  data/  models/  experiments/  docs/
```

## Development

```bash
pip install -e ".[parse,ml,semantic,api,dev]"
ruff check src scripts backend tests && mypy && pytest      # what CI runs
cd frontend && npm install && npm run build
```

Python 3.11–3.12 is recommended (best wheel availability for Tree-sitter, PyTorch and XGBoost).
