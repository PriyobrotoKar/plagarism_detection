# Stage 05 — Stage 3: Semantic Similarity (`codeplag.semantic`)

## Goal
Detect Type-4 (functionally equivalent) plagiarism with a fine-tuned code encoder while **not** flagging
independent solutions to the same problem. Implements report §"Stage 3" and objective **O4**.

## Dependencies
Stage 01 (ASTs for chunking), Stage 03 (training pairs). Libraries: `torch`, `transformers`.

## Tasks
- [ ] **Encoder wrapper**: load `microsoft/unixcoder-base` (primary) and `microsoft/graphcodebert-base`
  (alternative); mean-pool token embeddings → 768-d → ℓ2-normalise.
- [ ] **AST chunking**: function-level chunks; functions > 512 sub-word tokens split at statement
  boundaries with overlap.
- [ ] **Embedding cache**: each submission embedded once (keyed by content hash), batched inference, CPU/GPU/MPS.
- [ ] **Chunk matching**: `S_sem` = symmetric average of best-match chunk cosine; also max chunk cosine and
  min best-match similarity (fusion features); return top matching function pairs (explanation).
- [ ] **Contrastive fine-tuning script** (`train_encoder.py`): Siamese setup, InfoNCE with in-batch negatives
  + one mined hard negative per anchor; lr 2e-5 with linear warm-up, batch 32 pairs, τ = 0.05, 3–5 epochs,
  early stopping on validation ROC-AUC. Log with MLflow / W&B.
- [ ] Hard-negative mining from same-problem independent solutions.
- [ ] Save checkpoint + model card (data, hyper-parameters) to `models/`.

## Files produced
`src/codeplag/semantic/{encoder,chunking,cache,similarity}.py`, `scripts/train_encoder.py`,
`models/unixcoder-codeplag/`, `tests/semantic/*`

## Acceptance criteria
- Pre-trained vs fine-tuned comparison on validation set: fine-tuned ROC-AUC higher, hard-negative
  false-positive rate lower.
- Embedding a 300-submission cohort on CPU completes in a few minutes.
