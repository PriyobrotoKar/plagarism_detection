# codeplag — Build Stages

This folder breaks the implementation of the **hybrid, multi-stage source-code plagiarism detector**
into ordered build stages. Every stage follows the design fixed in the project report
(`Plagiarism_Detection_Report/`), the conference paper (`Conference_Paper/`) and the presentation.

**Pipeline (from the report, Fig. "Architecture"):**

```
Submissions + Template/Archive
        │
  Preprocessing  (Tree-sitter, comment/layout removal, token abstraction, template removal)
        │
  Stage 1 Lexical  (k-gram winnowing, IDF-weighted Jaccard + containment, MinHash LSH → candidates)
        │
   ┌────┴─────┐
 Stage 2      Stage 3
 Structural   Semantic
 (GST, AST    (fine-tuned UniXcoder,
  hashing)     Siamese cosine)
   └────┬─────┘
  Score Fusion  (XGBoost + Platt calibration → probability per pair)
        │
   ┌────┴─────┐
 Collusion    Explainable report
 (Louvain)    (aligned tiles + SHAP)
```

| # | Stage | Report section | Owner (report Table "Division of work") | Month (2027) |
|---|-------|----------------|------------------------------------------|--------------|
| 00 | [Project setup & scaffolding](00_project_setup.md) | Impl. §Software Architecture | All | Jan |
| 01 | [Preprocessing & normalisation](01_preprocessing.md) | Design §Preprocessing | Diptyajeet | Jan |
| 02 | [Stage 1 — Lexical fingerprinting & candidates](02_lexical_stage.md) | Design §Stage 1 | Diptyajeet | Jan–Feb |
| 03 | [Obfuscation toolkit & datasets](03_obfuscation_and_datasets.md) | Design §Data Acquisition | Ayandeep | Jan–Feb |
| 04 | [Stage 2 — Structural similarity](04_structural_stage.md) | Design §Stage 2 | Ayandeep | Feb–Mar |
| 05 | [Stage 3 — Semantic similarity](05_semantic_stage.md) | Design §Stage 3 | Priyobroto | Feb–Mar |
| 06 | [Score fusion & calibration](06_fusion.md) | Design §Score Fusion | Niladri | Mar–Apr |
| 07 | [Collusion clustering & evidence reports](07_clustering_and_reports.md) | Design §Collusion, §Explainability | Niladri | Mar–Apr |
| 08 | [End-to-end pipeline & CLI](08_pipeline_and_cli.md) | Impl. §User Interface | Priyobroto | Apr |
| 09 | [REST API, job queue & storage](09_api_and_backend.md) | Impl. §Architecture (service/data layer) | Niladri | Mar–Apr |
| 10 | [Web dashboard](10_web_dashboard.md) | Impl. §User Interface | Niladri | Apr |
| 11 | [Evaluation, baselines & ablations](11_evaluation.md) | Results chapter | All | Apr–May |
| 12 | [Packaging, CI, Docker, docs & pilot](12_packaging_and_release.md) | Impl. §Tech stack, Timeline row 8 | All | May |

## Status (December 2026)

All twelve stages are implemented, tested (141 tests, CI green) and documented in their files, with
deviations from the plan recorded under **Deviations**. Headline results: `11_evaluation.md`.
Open items that need the authors: Docker compose run on Linux, v1.0.0 release, course pilot, JPlag/Dolos
runs, SOCO and departmental data, T11 (LLM paraphrase), and the LaTeX report/paper update.

## Conventions

- Each stage file lists: **Goal**, **Inputs/dependencies**, **Tasks** (checklist), **Files produced**,
  **Acceptance criteria**. Tick tasks off (`- [x]`) as they are completed.
- The core library is a Python package `codeplag` under `src/codeplag/` (report: "modular Python package").
- Stages 00–02 and 04 need no GPU. Stage 05 training was planned for a ≥16 GB GPU; it ran on an
  8 GB Apple M2 with a reduced configuration (see `05_semantic_stage.md`). Inference works on CPU.
- Ordering: 00 → 01 → 02 → (03 ∥ 04 ∥ 05) → 06 → 07 → 08 → (09 → 10) → 11 → 12.
