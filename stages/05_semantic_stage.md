# Stage 05 — Stage 3: Semantic Similarity (`codeplag.semantic`)

## Goal
Detect Type-4 (functionally equivalent) plagiarism with a fine-tuned code encoder while **not** flagging
independent solutions to the same problem. Implements report §"Stage 3" and objective **O4**.

## Dependencies
Stage 01 (ASTs for chunking), Stage 03 (training pairs). Libraries: `torch`, `transformers`.

## Tasks
- [x] **Encoder wrapper**: load `microsoft/unixcoder-base` (primary) and `microsoft/graphcodebert-base`
  (alternative); mean-pool token embeddings → 768-d → ℓ2-normalise.
- [x] **AST chunking**: function-level chunks; functions > 512 sub-word tokens split at statement
  boundaries with overlap.
- [x] **Embedding cache**: each submission embedded once (keyed by content hash), batched inference, CPU/GPU/MPS.
- [x] **Chunk matching**: `S_sem` = symmetric average of best-match chunk cosine; also max chunk cosine and
  min best-match similarity (fusion features); return top matching function pairs (explanation).
- [x] **Contrastive fine-tuning script** (`train_encoder.py`): Siamese setup, InfoNCE with in-batch negatives
  + one mined hard negative per anchor; lr 2e-5 with linear warm-up, batch 32 pairs, τ = 0.05, 3–5 epochs,
  early stopping on validation ROC-AUC. Log with MLflow / W&B.
- [x] Hard-negative mining from same-problem independent solutions.
- [x] Save checkpoint + model card (data, hyper-parameters) to `models/`.

## Files produced
`src/codeplag/semantic/{encoder,chunking,cache,similarity}.py`, `scripts/train_encoder.py`,
`models/unixcoder-codeplag/`, `tests/semantic/*`

## Acceptance criteria
- Pre-trained vs fine-tuned comparison on validation set: fine-tuned ROC-AUC higher, hard-negative
  false-positive rate lower.
- Embedding a 300-submission cohort on CPU completes in a few minutes.

## Implementation notes
* `semantic.encoder.Encoder`: UniXcoder in encoder-only mode (`<s> <encoder-only> </s> code </s>`), mean
  pooling over real tokens, L2 normalisation; `embed` sorts by length and runs under `inference_mode`;
  `forward` keeps gradients for training. Device auto: CUDA > MPS > CPU. GraphCodeBERT works through the
  same class (`Encoder("microsoft/graphcodebert-base")`), but only UniXcoder was downloaded and trained.
* `semantic.chunking.chunk_source`: outermost functions (and Java constructors) with comments removed;
  functions longer than 512 sub-word tokens are split at body statements into windows that repeat the
  signature and overlap by ~64 tokens; leftover top-level code becomes a `<module>` chunk only if it has
  content beyond imports/includes/empty class shells.
* `semantic.cache.EmbeddingCache`: keyed by sha256(model fingerprint, chunk text), saved atomically as
  `.npz`; the fingerprint hashes model weights, so a retrained model never reuses stale vectors.
* `semantic.similarity`: template chunks are dropped (cosine ≥ 0.97 to an instructor-template chunk,
  keeping at least one chunk per submission); `sem_sim` = symmetric mean of best-match cosines, `sem_max`
  = best chunk pair, `sem_min_best` = weakest best match; the top-5 function pairs are returned as
  `ChunkMatch` evidence.
* `semantic.train` + `scripts/train_encoder.py`: hard negatives mined from the same problem and a
  different program family; symmetric InfoNCE (in-batch + hard negative, τ = 0.05); AdamW, linear
  warm-up/decay; validation (chunk-level `sem_sim` ROC-AUC, hard-negative FPR at 90% recall) every
  epoch; best checkpoint saved; early stopping; `training.json` model card written next to the weights
  (full card: `docs/model_card.md`).

## Deviations (memory: Apple M2 with 8 GB unified memory)
* **Batch 16 pairs instead of 32**, inputs truncated to **256** tokens during training, **embeddings and the
  lower 6 layers frozen**, gradient checkpointing. Batch 32 at full depth spent most of its time swapping
  (up to 296 s/step); with these settings a step takes 6–9 s and a 205-step epoch ~25 min.
* Logged to JSON lines (`models/unixcoder-codeplag/train_log.jsonl`) instead of MLflow / W&B: no
  tracking server is needed for one model, and the log goes into the report as is.
* 3 epochs (plan: 3–5): validation stopped improving after epoch 2 (early stopping, patience 1).

## Results
Pre-trained vs fine-tuned, chunk-level `sem_sim` (full table in `docs/model_card.md`):

| | val ROC-AUC | val hard-neg. FPR @ 90% recall | test ROC-AUC | test hard-neg. FPR @ 90% recall |
|---|---|---|---|---|
| pre-trained UniXcoder | 0.905 | 44.0% | 0.865 | 59.2% |
| fine-tuned (epoch 2) | **0.996** | **1.8%** | **0.992** | **4.7%** |

Both acceptance criteria on validation are met (higher ROC-AUC, lower hard-negative FPR), and the gain
holds on the untouched test split. In the fusion model the semantic group is the one whose removal
costs most (F1 0.971 → 0.964, recall at 1% FPR 0.961 → 0.935), and using the pre-trained instead of the
fine-tuned encoder costs most of that (Stage 11, Exp 4). Copy retrieval on POJ-104 (MAP@R by family)
rises from 0.485 to 0.957.

Training: 3 epochs × 205 steps, final loss ~0.02; epoch 1 took 25 min + validation, total ≈ 2 h on M2/MPS.
CPU embedding throughput (acceptance "300 submissions in a few minutes"): Stage 11, `exp5_runtime.csv`.
