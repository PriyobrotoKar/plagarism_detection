# Reproducing the models and the experiments

Every number in the report comes from these commands, run from the repository root with the
virtual environment active. Times are for an Apple M2 (8 GB, MPS); a CUDA GPU is several times faster.

```bash
# 1. data (Stage 03): download public datasets, build programs/pairs with T1–T10 obfuscated variants
python scripts/download_datasets.py irplag bigclonebench poj104
python scripts/build_dataset.py                       # data/processed/{programs,pairs}.jsonl, ~25 min

# 2. semantic encoder (Stage 05): contrastive fine-tuning of UniXcoder, ~2.5 h on M2
python scripts/train_encoder.py --epochs 3            # -> models/unixcoder-codeplag/
python scripts/train_encoder.py --eval-only --model models/unixcoder-codeplag --split test
python scripts/train_encoder.py --eval-only --model microsoft/unixcoder-base --split test

# 3. fusion (Stage 06): pair features on every split, then XGBoost + isotonic calibration
python scripts/build_features.py --encoder models/unixcoder-codeplag    # features.jsonl
python scripts/build_features.py --no-semantic                          # features_nosem.jsonl
python scripts/train_fusion.py                                          # -> models/fusion/
python scripts/train_fusion.py --features data/processed/features_nosem.jsonl --out models/fusion-nosem

# 4. experiments (Stage 11) -> experiments/results/*.csv
python scripts/build_features.py --encoder microsoft/unixcoder-base \
    --out data/processed/features_pretrained.jsonl                      # fine-tuning ablation
# published-tool baselines (optional; Java 21+, Node 18+; ~80 MB jar, ~470 MB node_modules, ~10 min)
gh release download v6.3.0 -R jplag/JPlag -p 'jplag-6.3.0-jar-with-dependencies.jar' -D ~/baselines
(cd ~/baselines && npm install @dodona/dolos@2.10.0)
python scripts/eval_external_baselines.py --jplag ~/baselines/jplag-6.3.0-jar-with-dependencies.jar \
    --dolos ~/baselines/node_modules/.bin/dolos                         # external_scores.jsonl
python scripts/run_experiments.py
python scripts/bench_runtime.py --sizes 50 100 200 400
python scripts/bench_runtime.py --sizes 50 100 --semantic
```

Seeds are fixed (`--seed 0` everywhere); the split is by problem and per dataset, so no problem, and
no obfuscated variant of a program, appears in two splits.
