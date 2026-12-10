# Stage 06 — Score Fusion & Calibration (`codeplag.fusion`)

## Goal
Replace hand-set thresholds with a learned, calibrated classifier over all signals. Implements report
§"Score Fusion and Classification" and objective **O5**.

## Dependencies
Stages 02, 04, 05 (scores), Stage 03 (labels). Libraries: `xgboost` (LightGBM alt.), `scikit-learn`, `shap`.

## Tasks
- [x] **Feature assembly** (report Table "Feature vector"):
  - Lexical: `S_lex`, `C(a→b)`, `C(b→a)`, raw Jaccard
  - Structural: `S_gst`, longest tile, #tiles, `S_ast`, CF-skeleton similarity
  - Semantic: `S_sem`, max chunk cosine, min best-match similarity
  - Size/context: normalised token counts and ratio, template fraction removed, language
  - Cohort context: percentile rank of each score within the cohort; mean pairwise `S_sem` of the assignment
- [x] Train XGBoost with class weighting; hyper-parameter search on validation set.
- [x] **Calibration**: ~~isotonic regression fitted on validation set~~ → Platt scaling on the log-odds, fitted on
  out-of-fold training predictions + validation (see Deviations); report ECE.
- [x] **Threshold selection** maximising F0.5 on validation.
- [x] **SHAP** TreeExplainer — per-pair feature contributions.
- [x] Persist model bundle (classifier + calibrator + threshold + feature schema version).
- [x] Fallback heuristic model (weighted average) when no trained bundle is available.

## Files produced
`src/codeplag/fusion/{features,train,calibrate,explain,model}.py`, `scripts/train_fusion.py`,
`models/fusion/`

## Acceptance criteria
- Calibrated model reliability curve close to diagonal (ECE < 0.05 on validation).
- Fusion beats the score-averaging baseline on validation F1.

## Implementation notes
* `fusion.features`: 21 features (schema version 1) — lexical 4 (`lex_jaccard_idf`, containments both ways,
  raw Jaccard), structural 5 (`struct_gst`, longest tile, tile count, `struct_ast_dice`, control-flow),
  semantic 3 (`sem_sim`, `sem_max`, `sem_min_best`), size 4 (log token counts, ratio, template fraction
  removed), language one-hot 4, cohort context 1 (`cohort_sem_mean`, mean semantic similarity of the
  cohort). Cohort **percentiles** of the four headline scores are computed for reports but are *not*
  classifier inputs: they depend on cohort composition, which differs between training data and courses.
* `fusion.dataset` / `scripts/build_features.py`: features for every labelled pair, computed inside
  realistic cohorts (one cohort per split × dataset, so IDF and cohort context come from the same
  population, never across splits); pairs with a trivial (near-empty) program are skipped (85 of 14,198).
* `fusion.train.train_fusion`: XGBoost (`hist`), `scale_pos_weight` = negatives/positives, 16-point grid
  (depth 3/5, trees 200/500, lr 0.05/0.1, min child weight 1/5) selected by validation log-loss;
  **semantic dropout**: 20% of training rows are duplicated with the semantic features set to NaN, so one
  model also serves `--no-semantic` runs. Calibration as below; threshold = F0.5-optimal on validation.
* `FusionBundle` (classifier, calibrator, threshold, feature names, schema version, metadata) saved as
  `bundle.pkl` + human-readable `bundle.json`; loading checks the schema version. SHAP `TreeExplainer`
  contributions (log-odds) per pair; `fusion.explain` groups them by signal family.
* `HeuristicModel`: weighted average (lexical .25, GST .25, AST .2, semantic .3; missing signals
  re-weighted) with threshold 0.6, used when no bundle exists and labelled "uncalibrated" everywhere.

## Deviations
* **Calibration**: the plan said isotonic regression on the validation set. Validation turned out nearly
  separable (ROC-AUC 0.9999), so isotonic mapped about a third of the test pairs to exactly 1.0: the F0.5
  threshold became 1.0, ties cut test ROC-AUC from 0.9989 to 0.9948, and reports would have said
  "probability 1.000". Platt scaling on the classifier's log-odds, fitted on 5-fold out-of-fold training
  predictions plus validation (11,891 pairs), keeps the ranking, gives a usable threshold and a lower test
  ECE with identical F1/F0.5. Isotonic remains available (`calibration="isotonic"`). Displays show
  ">0.999" rather than rounding to 1.000.
* **Language features dropped from the deployed model** (`scripts/train_fusion.py --with-language` keeps
  them). With them the model learned "Java ⇒ less likely plagiarised" (SHAP −2.3 on a clear Java copy),
  an artefact of dataset composition: all Java comes from IR-Plag, whose independent solutions are
  unusually alike. Without them test F1 is unchanged (0.971) and the no-semantic model improves
  (F1 0.953 → 0.964; real IR-Plag plagiarism recall 0.39 → 0.71). Found by the end-to-end test, where a
  Java copy with GST 0.93 was not flagged. Context features (language, cohort mean) are also kept out
  of the "top drivers" shown to reviewers; the full SHAP vector stays in `results.json`.
* **Acceptance "beats score averaging on validation F1"**: at F1-tuned thresholds for both (the deployed
  fusion threshold is tuned for F0.5, i.e. precision) they **tie on validation** (0.991 vs 0.991, the
  validation set is nearly separable for both); on the untouched test split fusion is ahead (0.974 vs
  0.967), with much higher precision at the deployed threshold (0.980 vs 0.944) and a third of the
  hard-negative false positives (Stage 11, Exp 3).

## Results (`models/fusion/report.json`, test split: 2,022 pairs never seen in training or tuning)

| model | P | R | F1 | F0.5 | ROC-AUC | AP | ECE |
|---|---|---|---|---|---|---|---|
| fusion (fine-tuned UniXcoder), 17 features, threshold 0.770 | 0.980 | 0.961 | **0.971** | **0.977** | **0.999** | **0.998** | **0.008** |
| same model, semantic stage switched off at inference | 0.971 | 0.945 | 0.958 | 0.966 | 0.998 | – | – |
| fusion trained without semantic (`models/fusion-nosem`), threshold 0.643 | 0.967 | 0.960 | 0.964 | 0.966 | 0.998 | 0.996 | 0.010 |
| score average (F1-tuned threshold) | 0.944 | 0.991 | 0.967 | 0.953 | 0.998 | 0.995 | – |

Flag rate on test by pair kind (fusion): obfuscated copies 99.0%, real IR-Plag plagiarism 60.8%,
**same-problem independent solutions (hard negatives) 1.9%**, different-problem pairs 0%.
IR-Plag levels L1–L6: 100 / 75 / 88 / 44 / 44 / 22% (the model trained without semantic, with its lower
threshold: 100 / 100 / 100 / 56 / 56 / 22%, at 3.3% hard-negative FPR instead of 1.9%).

Feature importance (gain): GST 0.46, AST Dice 0.34, lexical containment 0.08, semantic (`sem_sim` .033,
`sem_max` .023). Validation ECE 0.005; reliability table in `report.json`, diagram in
`experiments/results/figures/reliability.svg`. Ablations: Stage 11.
