# Stage 06 — Score Fusion & Calibration (`codeplag.fusion`)

## Goal
Replace hand-set thresholds with a learned, calibrated classifier over all signals. Implements report
§"Score Fusion and Classification" and objective **O5**.

## Dependencies
Stages 02, 04, 05 (scores), Stage 03 (labels). Libraries: `xgboost` (LightGBM alt.), `scikit-learn`, `shap`.

## Tasks
- [ ] **Feature assembly** (report Table "Feature vector"):
  - Lexical: `S_lex`, `C(a→b)`, `C(b→a)`, raw Jaccard
  - Structural: `S_gst`, longest tile, #tiles, `S_ast`, CF-skeleton similarity
  - Semantic: `S_sem`, max chunk cosine, min best-match similarity
  - Size/context: normalised token counts and ratio, template fraction removed, language
  - Cohort context: percentile rank of each score within the cohort; mean pairwise `S_sem` of the assignment
- [ ] Train XGBoost with class weighting; hyper-parameter search on validation set.
- [ ] **Calibration**: isotonic regression (Platt alternative) fitted on validation set; report ECE.
- [ ] **Threshold selection** maximising F0.5 on validation.
- [ ] **SHAP** TreeExplainer — per-pair feature contributions.
- [ ] Persist model bundle (classifier + calibrator + threshold + feature schema version).
- [ ] Fallback heuristic model (weighted average) when no trained bundle is available.

## Files produced
`src/codeplag/fusion/{features,train,calibrate,explain,model}.py`, `scripts/train_fusion.py`,
`models/fusion/`

## Acceptance criteria
- Calibrated model reliability curve close to diagonal (ECE < 0.05 on validation).
- Fusion beats the score-averaging baseline on validation F1.
