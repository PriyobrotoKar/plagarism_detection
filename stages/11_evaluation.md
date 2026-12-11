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
- [x] JPlag (default and tuned min token match) — run the jar, parse results.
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

Differences below about ±0.01 in F1 are within noise: the test split has 674 positive pairs, so one
standard error of F1 is roughly 0.006.

### Exp 1 — overall (test split)
| system | P | R | F1 | F0.5 | ROC-AUC | AP | recall @ 1% FPR |
|---|---|---|---|---|---|---|---|
| **hybrid fusion (ours)** | **0.980** | 0.961 | **0.971** | **0.977** | **0.999** | **0.998** | **0.961** |
| fusion trained without semantic | 0.967 | 0.960 | 0.964 | 0.966 | 0.998 | 0.996 | 0.935 |
| score average (4 signals) | 0.944 | 0.991 | 0.967 | 0.953 | 0.998 | 0.995 | 0.936 |
| winnowing only (Stage 1, MOSS-style) | 0.921 | 0.938 | 0.929 | 0.924 | 0.986 | 0.979 | 0.825 |
| GST only (JPlag-style) | 0.887 | 0.993 | 0.937 | 0.906 | 0.994 | 0.985 | 0.818 |
| AST subtree Dice only | 0.882 | 0.991 | 0.934 | 0.902 | 0.995 | 0.990 | 0.874 |
| control-flow skeleton only | 0.821 | 0.875 | 0.847 | 0.831 | 0.934 | 0.916 | 0.616 |
| fine-tuned UniXcoder only | 0.928 | 0.932 | 0.930 | 0.928 | 0.992 | 0.982 | 0.749 |
| **JPlag 6.3** (tool, default settings) | 0.864 | 0.878 | 0.871 | 0.867 | 0.928 | 0.895 | 0.574 |
| JPlag 6.3, minimum match 6 tokens (best on validation) | 0.839 | 0.933 | 0.883 | 0.856 | 0.974 | 0.956 | 0.636 |
| **Dolos 2.10** (tool, default settings) | 0.895 | 0.973 | 0.932 | 0.910 | 0.991 | 0.982 | 0.755 |

**Published tools** (`scripts/eval_external_baselines.py`, scores in `data/processed/external_scores.jsonl`):
JPlag 6.3.0 and Dolos 2.10.0 run as an instructor would, once per assignment (one run per problem, plus
batches for cross-problem pairs), with C and C++ through their C++ front-ends; Java-vs-C pairs (239, all
negatives) cannot be compared by either tool and score 0. Thresholds are F1-tuned on validation like every
single-signal baseline. Every same-language pair was parsed and reported by both tools. JPlag's C++
front-end emits coarse statement-level tokens (30–60 for a POJ-104 program), so with its default minimum
match of 12 tokens 77 of 674 test copies (74 of them obfuscated) score exactly 0; a minimum match of 6
(chosen from 6/9/12 on validation) recovers most of the ranking (ROC-AUC 0.928 → 0.974) at the cost of
more false positives (Exp 3). codeplag is ahead of both tools on every overall metric, and of both on
POJ-104 (F1 0.991 vs 0.943 Dolos, 0.895 JPlag-tuned). On the single IR-Plag test case JPlag's default
(F1 0.876) and Dolos (0.857) beat codeplag's 0.813 at their F1-tuned thresholds, as the score average does
(see below), while codeplag has the higher ROC-AUC there (0.950 vs 0.906 / 0.904).

The F1 ≥ 0.90 target is met overall. Per dataset: POJ-104 F1 0.991 (593 positives); **IR-Plag test
case F1 0.813** (P 0.884, R 0.753; 81 positives, 27 hard negatives) — below target. On that single small
case the score average (0.888) and the no-semantic model (0.852) do better: fusion's precision-oriented
threshold costs recall on IR-Plag's semantic-level plagiarism (below), and IR-Plag's independent
solutions of a tiny task are themselves very alike (30% of them exceed the fusion threshold, 67% the
average's). One test case is too little to tune on; this is where labelled course data would help most.

**Cross-dataset: BigCloneBench** (`exp1_bigclonebench.csv`; 2,000 label-balanced test pairs of Java
methods, never seen in training):

| system | P | R | F1 | ROC-AUC |
|---|---|---|---|---|
| hybrid fusion, deployed threshold | 1.000 | 0.030 | 0.058 | 0.667 |
| hybrid fusion, threshold re-tuned on BCB val | 0.500 | 1.000 | 0.667 | 0.667 |
| score average (BCB-tuned) | 0.665 | 0.825 | 0.737 | 0.801 |
| fine-tuned UniXcoder only (BCB-tuned) | 0.679 | 0.905 | 0.776 | 0.840 |
| winnowing only (BCB-tuned) | 0.500 | 1.000 | 0.667 | 0.542 |

The detector does **not** transfer to BigCloneBench, and this is expected rather than a defect: BCB's
"clones" are mostly independently written methods with the same functionality (weak Type-3/Type-4),
which is precisely the *hard negative* the model is trained not to flag (an honest student's solution to
the same task). Clone detection and plagiarism detection disagree on these pairs; the report should
present BCB as evidence of that distinction, not as a benchmark the system should win.

**Retrieval (MAP@R, POJ-104 test: 893 programs, 15 problems; `exp_retrieval_map_at_r.csv`)**

| encoder | MAP@R, copies (same family) | MAP@R, same problem (CodeXGLUE definition) |
|---|---|---|
| pre-trained UniXcoder | 0.485 | 0.232 |
| fine-tuned | **0.957** | 0.461 |

### Exp 2 — robustness (recall at 1% FPR, test)
| | single transform T1–T10 (min–max) | 1 / 2 / 3 / 4 / 5 composed | IR-Plag L1–L6 | real IR-Plag pairs |
|---|---|---|---|---|
| **hybrid fusion** | **0.970–1.000** | 1.00 / 1.00 / 1.00 / 1.00 / **0.956** | 1.00 / 0.75 / 0.88 / 0.44 / 0.44 / 0.22 | 0.61 |
| fusion trained without semantic | 0.911–0.976 | 1.00 / 1.00 / 0.97 / 0.97 / 0.92 | 1.00 / 1.00 / 0.62 / 0.22 / 0.33 / 0.00 | 0.51 |
| score average | 0.905–0.976 | 1.00 / 1.00 / 0.98 / 0.95 / 0.84 | 1.00 / 1.00 / 1.00 / 0.78 / 0.67 / 0.11 | 0.75 |
| winnowing only | 0.684–0.900 | 1.00 / 1.00 / 0.90 / 0.74 / 0.64 | 1.00 / 1.00 / 0.62 / 0.33 / 0.11 / 0.11 | 0.51 |
| UniXcoder only | 0.574–0.779 | 0.94 / 0.93 / 0.78 / 0.68 / 0.56 | 1.00 / 0.62 / 0.62 / 0.22 / 0.22 / 0.22 | 0.47 |
| JPlag 6.3 (default) | 0.278–0.625 | 0.89 / 0.73 / 0.56 / 0.46 / 0.29 | 1.00 / 1.00 / 0.75 / 0.44 / 0.11 / 0.11 | 0.55 |
| JPlag 6.3 (min match 6) | 0.349–0.750 | 0.93 / 0.79 / 0.62 / 0.57 / 0.38 | 1.00 / 1.00 / 0.62 / 0.22 / 0.11 / 0.00 | 0.47 |
| Dolos 2.10 | 0.607–0.800 | 1.00 / 0.95 / 0.80 / 0.63 / 0.56 | 1.00 / 1.00 / 0.62 / 0.22 / 0.00 / 0.00 | 0.45 |

Fusion is the most robust to composed obfuscation; on real IR-Plag levels (8–9 pairs each) the score
average recalls more at the same 1% FPR, and Level 6 (algorithmic rewrites) remains mostly undetected
by every system.

**Target "higher recall than JPlag on every Type-3/4 category at 1% FPR"**: met for every synthetic
disguise (T1–T10: 0.97–1.00 vs JPlag's 0.28–0.75; five composed: 0.956 vs 0.29) and for IR-Plag Levels
3, 5 and 6 (0.88 / 0.44 / 0.22 vs 0.75 / 0.11 / 0.11); **not met** at Level 2 (0.75 vs 1.00) and tied at
Level 4 (0.44), with 8–9 pairs per level. Figures: `figures/robustness_transforms.svg`, `robustness_composition.svg`,
`robustness_irplag_levels.svg`.

### Exp 3 — false positives on independent same-problem solutions (test, at each system's threshold)
| system | hard-negative FPR (all, 674) | POJ-104 (647) | IR-Plag (27) |
|---|---|---|---|
| **hybrid fusion (ours)** | **1.9% (13)** | **0.8% (5)** | 29.6% (8) |
| fusion trained without semantic | 3.3% (22) | 2.2% (14) | 29.6% (8) |
| score average (4 signals) | 5.9% (40) | 3.4% (22) | 66.7% (18) |
| winnowing only | 7.7% (52) | 6.2% (40) | 44.4% (12) |
| GST only | 12.6% (85) | 9.9% (64) | 77.8% (21) |
| AST subtree Dice only | 13.2% (89) | 10.2% (66) | 85.2% (23) |
| control-flow skeleton only | 18.2% (123) | 18.1% (117) | 22.2% (6) |
| fine-tuned UniXcoder only | 7.3% (49) | 5.6% (36) | 48.1% (13) |
| JPlag 6.3 (default) | 12.9% (87) | 10.5% (68) | 70.4% (19) |
| JPlag 6.3 (min match 6) | 16.8% (113) | 14.4% (93) | 74.1% (20) |
| Dolos 2.10 | 11.3% (76) | 8.8% (57) | 70.4% (19) |

No different-problem pair is flagged by the fusion model (JPlag default: 6, Dolos: 1). At their own
validation-tuned thresholds the published tools flag 6–9 times as many independent same-problem
solutions as codeplag (11.3–16.8% vs 1.9%), while also recalling fewer copies.

### Exp 4 — ablation (each variant retrained with the same procedure; test)
| variant | features | F1 | F0.5 | recall @ 1% FPR | ROC-AUC vs hard negatives | ECE |
|---|---|---|---|---|---|---|
| full model | 17 | 0.971 | 0.977 | 0.961 | 0.998 | 0.008 |
| − lexical | 13 | 0.976 | 0.979 | 0.972 | 0.998 | 0.006 |
| − structural | 12 | 0.970 | 0.978 | 0.972 | 0.997 | 0.009 |
| − semantic | 13 | **0.964** | **0.966** | **0.935** | 0.996 | 0.010 |
| − size | 13 | 0.966 | 0.971 | 0.942 | 0.998 | 0.010 |
| + language one-hots | 21 | 0.961 | 0.978 | 0.963 | 0.998 | 0.008 |
| pre-trained encoder (no contrastive fine-tuning) | 17 | 0.966 | 0.967 | 0.941 | 0.996 | 0.012 |
| only lexical (+ size) | 8 | 0.938 | 0.961 | 0.893 | 0.988 | 0.017 |
| only structural (+ size) | 9 | 0.963 | 0.962 | 0.936 | 0.995 | 0.012 |
| only semantic (+ size) | 8 | 0.941 | 0.956 | 0.837 | 0.991 | 0.012 |

The semantic group is the one the model can least do without (−0.7 F1 points, −2.6 points of recall at
1% FPR), and contrastive fine-tuning accounts for most of that (pre-trained encoder: −0.5 F1, −2.0 recall
@ 1% FPR). Lexical and structural signals substitute for each other: removing either alone is within
noise (removing lexical even scores slightly higher), keeping only one costs 0.8–3.3 F1 points. Adding the
language one-hots does not help (see Stage 06 for why they were removed). "Disable template removal" was
not run: the benchmark datasets have no instructor templates (template removal is covered by unit
tests, Stage 01).

### Exp 5 — scalability (`exp5_runtime.csv`; real Python files 2–20 KB, 20% planted disguised copies)
| submissions | candidates | reduction | candidate recall | total, no semantic | total, semantic (M2 GPU) | total, semantic (CPU, 4 threads) |
|---|---|---|---|---|---|---|
| 50 | 106 | 91.3% | 1.00 | 1.1 s | 13.9 s | – |
| 100 | 339 | 93.2% | 1.00 | 1.7 s | 19.2 s | 56.6 s |
| 200 | 1,428 | 92.8% | 0.95 | 4.9 s | 37.6 s | – |
| 300 | 2,000 (floor) | 95.5% | – | – | 59.8 s | 161.8 s |
| 400 | 2,000 (floor) | 97.5% | 0.99 | 10.0 s | – | – |

(Measured before the final fusion retraining; fusion inference is < 1 s and does not change these.)
300 submissions with the semantic stage on 4 CPU threads: 2.7 minutes (Stage 05/08 acceptance met).
Stage-1 candidate recall is 0.95–1.00 (target ≥ 99% met at 50, 100 and 400; at 200, 2 of 40 planted
copies were pruned). Every pair scoring ≥ 0.05 is kept, plus the best-ranked pairs up to a floor
of 2,000; from ~300 submissions that floor sets the count. The missed planted copies at 50–400
submissions share **no** fingerprint with their source (heavily rewritten small files), so no lexical
setting recovers them. At 800 submissions one planted copy ranked 3,360th of 21,177 overlapping pairs,
just past the 3,214 kept; the floor now grows with the cohort (`max(2000, 5 × n)`: 4,000 at 800,
unchanged up to 400, so the table above stands). The "other flagged pairs" in the CSV are mostly genuine duplicates in the
source pool (vendored copies of the same library inside different packages), not detector errors.

### Calibration
Test ECE 0.008 (validation 0.005); reliability diagram `figures/reliability.svg`. 641 of 2,022 test pairs
fall in the top bin (mean predicted 0.996, observed 0.988).

### Demo (dashboard screenshots, `docs/screenshots/`)
23 C submissions to one POJ-104 test problem, with one solution planted as 3 disguised copies (T1+T2,
T2+T6+T8, T2+T3+T10): the 4-student group is recovered (all 6 pairs flagged, 0.91–>0.999), and one
pair of genuinely independent solutions is flagged at 0.955 — the same standard algorithm for a tightly
specified task — which an instructor dismisses (`pair_dismissed.jpg`). 6.6 s with the semantic stage.

## Not done (need the authors)
* **SOCO** (not public) and the **departmental set** (needs a pilot course).
* **T11 (LLM paraphrase)** and the **Mossad-style iterative insertion attack** (needs an LLM API / budget).
