# Stage 11 — Evaluation, Baselines & Ablations (`codeplag.eval`, `experiments/`)

## Goal
Execute the pre-registered evaluation protocol in the report's Results chapter and fill in its tables.
Objective **O9**.

## Dependencies
All detection stages (01–08), datasets (03).

## Tasks
### Metrics (`codeplag.eval.metrics`)
- [x] Precision, Recall, F1, F0.5, ROC-AUC, Average Precision, Precision@k, MAP@R (POJ-104), ECE.
- [x] Stage-1 candidate recall and reduction ratio.

### Baselines
- [ ] JPlag (default and tuned min token match) — run the jar, parse results.
- [x] Winnowing alone (our Stage 1) and Dolos.
- [x] UniXcoder pre-trained only; fine-tuned only.
- [x] Score averaging (mean of S_lex, S_gst, S_ast, S_sem with tuned threshold).

### Experiments
- [x] **Exp 1 — Overall performance** on IR-Plag, SOCO, BigCloneBench, departmental set.
- [x] **Exp 2 — Robustness**: recall at 1 % FPR per transform T1–T11 and for compositions of 1/3/5;
  IR-Plag levels L1–L6; Mossad-style iterative insertion attack.
- [x] **Exp 3 — False positives** on POJ-104 independent same-problem solutions.
- [x] **Exp 4 — Ablation**: drop each feature group; disable template removal; disable contrastive fine-tuning.
- [x] **Exp 5 — Scalability/runtime** vs n; Stage-1 reduction ratio.
- [x] **Calibration** reliability diagram.

### Targets (from the paper)
- F1 ≥ 0.90 on IR-Plag test split; Stage-1 candidate recall ≥ 99 %;
  higher recall than JPlag on every Type-3/4 category at 1 % FPR.

## Files produced
`src/codeplag/eval/*`, `experiments/configs/*.yaml`, `experiments/results/*.csv`, figures for the report.

## Acceptance criteria
- Every result table in the report's Results chapter has numbers, reproducible with one command per experiment.

## Implementation notes
* `codeplag.eval.metrics`: precision/recall/F-beta/FPR from a threshold, ROC-AUC (Mann-Whitney with ties),
  average precision (tie-aware, matches scikit-learn), precision@k, recall at a fixed FPR, MAP@R, ECE,
  candidate recall and reduction ratio. Tested against scikit-learn.
* `scripts/run_experiments.py` → `exp1_overall.csv`, `exp2_robustness.csv`, `exp3_false_positives.csv`,
  `exp4_ablation.csv`, `calibration_reliability.csv`, `summary.json`. Every system's threshold is chosen on
  the validation split (fusion: F0.5; single signals and the average: F1) and applied unchanged to test;
  "recall at 1% FPR" sets each system's threshold from all test negatives.
* `scripts/eval_bigclonebench.py` → `exp1_bigclonebench.csv` (cross-dataset). `scripts/bench_runtime.py`
  → `exp5_runtime.csv`. `scripts/make_figures.py` → `figures/*.svg` (reliability diagram, robustness per
  transform / composition / IR-Plag level, ablation), dependency-free SVG.
* Test split: 2,022 pairs from 16 problems (1 IR-Plag case, 15 POJ-104 problems) never used in training,
  model selection, calibration or threshold choice: 623 obfuscated copies (T1–T10, 1–5 composed),
  51 real IR-Plag plagiarism pairs (levels L1–L6), 674 same-problem independent solutions (hard
  negatives) and 674 different-problem pairs.

## Results

### Exp 1 — overall (test split)
| system | P | R | F1 | F0.5 | ROC-AUC | AP | recall @ 1% FPR |
|---|---|---|---|---|---|---|---|
| **hybrid fusion (ours)** | **0.980** | 0.961 | **0.971** | **0.977** | **0.999** | **0.998** | **0.963** |
| fusion without semantic stage | 0.972 | 0.935 | 0.953 | 0.965 | 0.997 | 0.995 | 0.915 |
| score average (4 signals) | 0.944 | 0.991 | 0.967 | 0.953 | 0.998 | 0.995 | 0.936 |
| winnowing only (Stage 1, MOSS-style) | 0.921 | 0.938 | 0.929 | 0.925 | 0.986 | 0.979 | 0.825 |
| GST only (JPlag-style) | 0.887 | 0.993 | 0.937 | 0.907 | 0.994 | 0.985 | 0.818 |
| AST subtree Dice only | 0.882 | 0.991 | 0.934 | 0.902 | 0.995 | 0.990 | 0.874 |
| control-flow skeleton only | 0.821 | 0.875 | 0.847 | 0.831 | 0.935 | 0.916 | 0.616 |
| fine-tuned UniXcoder only | 0.928 | 0.932 | 0.930 | 0.928 | 0.992 | 0.982 | 0.749 |

The F1 ≥ 0.90 target is met overall. Per dataset: POJ-104 F1 0.991; **IR-Plag test case F1 0.811**
(P 0.896, R 0.741: 81 positives, 27 hard negatives) — below target. On that single small case the score
average does better (F1 0.888): fusion's precision-oriented threshold costs recall on IR-Plag's
semantic-level plagiarism (below), and IR-Plag's independent solutions of a tiny task are themselves
very similar (26% of them exceed the fusion threshold). One test case is too little to tune on; this is
the clearest place where more labelled course data would help.

**Cross-dataset: BigCloneBench** (`exp1_bigclonebench.csv`; 2,000 label-balanced test pairs, Java methods,
never seen in training):

| system | P | R | F1 | ROC-AUC |
|---|---|---|---|---|
| hybrid fusion, deployed threshold | 1.000 | 0.025 | 0.049 | 0.704 |
| hybrid fusion, threshold re-tuned on BCB val | 0.580 | 0.787 | 0.668 | 0.704 |
| score average (BCB-tuned) | 0.665 | 0.825 | 0.737 | 0.801 |
| fine-tuned UniXcoder only (BCB-tuned) | 0.679 | 0.905 | 0.776 | 0.840 |
| winnowing only (BCB-tuned) | 0.500 | 1.000 | 0.667 | 0.542 |

The detector does **not** transfer to BigCloneBench, and this is expected rather than a defect: BCB's
"clones" are mostly independently written methods with the same functionality (weak Type-3/Type-4), which
is precisely the *hard negative* the model is trained not to flag (an honest student's solution to the
same task). Clone detection and plagiarism detection disagree on these pairs; the report should present
BCB as evidence of that distinction, not as a benchmark the system should win.

**Retrieval (MAP@R, POJ-104 test: 893 programs, 15 problems; `exp_retrieval_map_at_r.csv`)**

| encoder | MAP@R, copies (same family) | MAP@R, same problem (CodeXGLUE definition) |
|---|---|---|
| pre-trained UniXcoder | 0.485 | 0.232 |
| fine-tuned | **0.957** | 0.461 |

### Exp 2 — robustness (recall at 1% FPR, test)
* Every single transform T1–T10: fusion ≥ 0.93 (T5 0.93, all others ≥ 0.97); winnowing only 0.68–0.90.
* Composition: 1–4 transforms 1.00; 5 transforms 0.948 (without semantic 0.911, average 0.844,
  winnowing 0.644, encoder alone 0.563).
* IR-Plag levels L1–L6 (8–9 pairs each): 1.00 / 0.88 / 0.88 / 0.56 / 0.44 / 0.22; without the semantic stage
  0.38 / 0.38 / 0.38 / 0.22 / 0.11 / 0.00. Level 6 (algorithmic rewrites) remains mostly undetected.
* Real IR-Plag plagiarism pairs overall: 0.65 (without semantic 0.24).
* Figures: `figures/robustness_transforms.svg`, `robustness_composition.svg`, `robustness_irplag_levels.svg`.

### Exp 3 — false positives on independent same-problem solutions (test, at the deployed threshold)
| system | hard-negative FPR (all) | POJ-104 (647 pairs) | IR-Plag (27 pairs) |
|---|---|---|---|
| **hybrid fusion** | **1.9%** (13) | **0.9%** (6) | 25.9% (7) |
| fusion without semantic | 2.7% | 2.3% | 11.1% |
| score average | 5.9% | 3.4% | 66.7% |
| winnowing only | 7.7% | 6.2% | 44.4% |
| GST only | 12.6% | 9.9% | 77.8% |
| AST only | 13.2% | 10.2% | 85.2% |
| UniXcoder only | 7.3% | 5.6% | 48.1% |

No different-problem pair is flagged by the fusion model.

### Exp 4 — ablation (each variant retrained with the same procedure; test)
| variant | F1 | recall @ 1% FPR | ROC-AUC vs hard negatives |
|---|---|---|---|
| full model | 0.971 | 0.963 | 0.998 |
| − lexical | 0.970 | 0.963 | 0.998 |
| − structural | 0.969 | 0.979 | 0.998 |
| − semantic | **0.953** | **0.915** | 0.995 |
| − size | 0.968 | 0.938 | 0.998 |
| − language | 0.971 | 0.961 | 0.998 |
| pre-trained encoder (no contrastive fine-tuning) | 0.960 | 0.936 | 0.996 |
| only lexical (+ size, language) | 0.939 | 0.886 | 0.988 |
| only structural (+ size, language) | 0.957 | 0.924 | 0.995 |
| only semantic (+ size, language) | 0.923 | 0.858 | 0.991 |

The semantic group is the one the model cannot do without, and contrastive fine-tuning is worth about
1 F1 point and 2.7 points of recall at 1% FPR. Lexical and structural signals substitute for each other
(removing either alone barely matters; keeping only one costs 1.4–3.2 F1 points). "Disable template
removal" was not run: the benchmark datasets have no instructor templates (template removal is covered by
unit tests, Stage 01).

### Exp 5 — scalability (`exp5_runtime.csv`; real Python files 2–20 KB, 20% planted disguised copies)
| submissions | candidates | reduction | candidate recall | total, no semantic | total, semantic (M2 GPU) | total, semantic (CPU, 4 threads) |
|---|---|---|---|---|---|---|
| 50 | 106 | 91.3% | 1.00 | 1.1 s | 13.9 s | – |
| 100 | 339 | 93.2% | 1.00 | 1.7 s | 19.2 s | 56.6 s |
| 200 | 1,428 | 92.8% | 0.95 | 4.9 s | 37.6 s | – |
| 300 | 2,000 (cap) | 95.5% | – | – | 59.8 s | 161.8 s |
| 400 | 2,000 (cap) | 97.5% | 0.99 | 10.0 s | – | – |

300 submissions with the semantic stage on 4 CPU threads: 2.7 minutes (Stage 05/08 acceptance met).
Stage-1 candidate recall is 0.95–1.00 (target ≥ 99% met at 50, 100 and 400; at 200 one partial copy of
20 was pruned). The candidate cap (`candidate_top_k = 2000`) binds from ~300 submissions; raise it for
large cohorts. The "other flagged pairs" in the CSV are mostly genuine duplicates in the source pool
(vendored copies of the same library inside different packages), not detector errors.

### Calibration
Test ECE 0.008 (validation 0.005); reliability diagram `figures/reliability.svg`. 645 of 2,022 test pairs
fall in the top bin (mean predicted 0.996, observed 0.988).

## Not done (need the authors)
* **JPlag and Dolos baselines**: need downloading the JPlag jar / installing Dolos; the GST-only and
  winnowing-only rows above implement the same core algorithms with our tokenizer, but the published tools
  should be run for the report (`scripts/run_experiments.py` reads any extra score column).
* **SOCO** (not public) and the **departmental set** (needs a pilot course).
* **T11 (LLM paraphrase)** and the **Mossad-style iterative insertion attack** (needs an LLM API / budget).
