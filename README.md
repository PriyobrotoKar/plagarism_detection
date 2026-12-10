# codeplag — Hybrid Source-Code Plagiarism Detection

Final-year project (CSE-AIML). A multi-stage detector for programming assignments that combines
**lexical** (winnowing + MinHash LSH), **structural** (Greedy String Tiling + AST subtree hashing) and
**semantic** (contrastively fine-tuned UniXcoder) evidence, fused by a calibrated XGBoost classifier,
with collusion clustering and side-by-side evidence reports.

The build plan lives in [`stages/`](stages/README.md).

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
tests/  scripts/  data/  models/  experiments/  notebooks/
```

## Setup

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # core + tests
pip install -e ".[parse,ml]"     # Tree-sitter + classical ML (Stages 01–07)
pip install -e ".[semantic]"     # PyTorch + Transformers (Stage 05)
pytest
codeplag --help
```

Python 3.11–3.12 is recommended (best wheel availability for Tree-sitter, PyTorch and XGBoost).
