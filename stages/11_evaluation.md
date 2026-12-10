# Stage 11 — Evaluation, Baselines & Ablations (`codeplag.eval`, `experiments/`)

## Goal
Execute the pre-registered evaluation protocol in the report's Results chapter and fill in its tables.
Objective **O9**.

## Dependencies
All detection stages (01–08), datasets (03).

## Tasks
### Metrics (`codeplag.eval.metrics`)
- [ ] Precision, Recall, F1, F0.5, ROC-AUC, Average Precision, Precision@k, MAP@R (POJ-104), ECE.
- [ ] Stage-1 candidate recall and reduction ratio.

### Baselines
- [ ] JPlag (default and tuned min token match) — run the jar, parse results.
- [ ] Winnowing alone (our Stage 1) and Dolos.
- [ ] UniXcoder pre-trained only; fine-tuned only.
- [ ] Score averaging (mean of S_lex, S_gst, S_ast, S_sem with tuned threshold).

### Experiments
- [ ] **Exp 1 — Overall performance** on IR-Plag, SOCO, BigCloneBench, departmental set.
- [ ] **Exp 2 — Robustness**: recall at 1 % FPR per transform T1–T11 and for compositions of 1/3/5;
  IR-Plag levels L1–L6; Mossad-style iterative insertion attack.
- [ ] **Exp 3 — False positives** on POJ-104 independent same-problem solutions.
- [ ] **Exp 4 — Ablation**: drop each feature group; disable template removal; disable contrastive fine-tuning.
- [ ] **Exp 5 — Scalability/runtime** vs n; Stage-1 reduction ratio.
- [ ] **Calibration** reliability diagram.

### Targets (from the paper)
- F1 ≥ 0.90 on IR-Plag test split; Stage-1 candidate recall ≥ 99 %;
  higher recall than JPlag on every Type-3/4 category at 1 % FPR.

## Files produced
`src/codeplag/eval/*`, `experiments/configs/*.yaml`, `experiments/results/*.csv`, figures for the report.

## Acceptance criteria
- Every result table in the report's Results chapter has numbers, reproducible with one command per experiment.
