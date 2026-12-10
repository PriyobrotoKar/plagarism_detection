# Model card: `unixcoder-codeplag` (semantic encoder) and `fusion` (classifier)

## unixcoder-codeplag

* **Base model**: `microsoft/unixcoder-base` (RoBERTa-style, 125M parameters), encoder-only mode
  (`<s> <encoder-only> </s> code </s>`), mean pooling over real tokens, L2-normalised 768-d vectors.
* **Task**: embed a function (or a whole small program) so that a disguised copy is closer to its
  source than an independent solution of the *same problem* is.
* **Training data**: training split of `data/processed` (Stage 03): 3,278 anchor/positive pairs
  (3,028 obfuscated variants T1–T10 of POJ-104 and IR-Plag programs, 250 real IR-Plag plagiarism
  pairs), each with one mined hard negative (an independent solution of the same problem). C, C++, Java.
  No problem in the validation or test split appears in training.
* **Objective**: symmetric InfoNCE with in-batch negatives plus the hard negative, temperature 0.05.
* **Hyper-parameters**: 16 pairs per batch, lr 2e-5 (10% linear warm-up, linear decay), weight decay
  0.01, inputs truncated to 256 sub-word tokens, embeddings and the lower 6 of 12 layers frozen
  (43M trainable parameters), gradient checkpointing; 3 epochs with early stopping on validation
  ROC-AUC (patience 1): best epoch 2. Apple M2 (MPS), ~25 min per epoch.
* **Evaluation** (function-chunk cosine `sem_sim` between the two programs of each pair; hard-negative
  FPR = share of same-problem independent pairs scored above the threshold that keeps 90% recall):

| split | model | ROC-AUC | ROC-AUC vs hard negatives | hard-neg. FPR @ 90% recall | easy-neg. FPR @ 90% recall |
|---|---|---|---|---|---|
| validation (2,142 pairs) | pre-trained | 0.905 | 0.863 | 44.0% | 17.5% |
| validation | **fine-tuned** | **0.996** | **0.992** | **1.8%** | **0.0%** |
| test (2,022 pairs) | pre-trained | 0.865 | 0.816 | 59.2% | 31.0% |
| test | **fine-tuned** | **0.992** | **0.983** | **4.7%** | **0.0%** |

  Mean similarity on test, pre-trained → fine-tuned: copies 0.82 → 0.86, same-problem independent
  solutions 0.63 → 0.36, unrelated programs 0.51 → 0.08. Fine-tuning mostly *pushes independent solutions
  apart*; the pre-trained model rates any two solutions of one problem as similar.

* **Limitations**: trained on competitive-programming-style problems (POJ-104) and IR-Plag's small Java
  tasks; Python is only seen through pre-training. Obfuscations are rule-based (T1–T10); LLM paraphrasing
  (T11) was not in training. The 256-token training truncation means long functions are represented by
  their first part during training (inference uses up to 512 tokens with overlapping windows).

## fusion

XGBoost on 17 pair features (lexical, structural, semantic, size, cohort context; language one-hots
removed as a dataset shortcut), Platt calibration on out-of-fold training + validation predictions,
flagging threshold 0.770 (F0.5-optimal on validation). Test: precision 0.980, recall 0.961, F1 0.971,
ROC-AUC 0.999, ECE 0.008; same-problem independent solutions flagged 1.9%. Does not transfer to
BigCloneBench functional clones (by design: those are independent implementations). Details and
ablations: `stages/06_fusion.md`, `stages/11_evaluation.md`.

## Intended use

Ranking pairs of student submissions **for human review** within one assignment. The probability is
calibrated on the training distribution (obfuscated copies and IR-Plag), not on a particular course: a
course with very short or tightly specified exercises will show more high-similarity independent pairs.
Not for automated penalties. See `docs/privacy.md`.
