"""Contrastive fine-tuning of the encoder (report §Stage 3, "Contrastive fine-tuning").

Siamese set-up (one shared encoder). Each training example is an anchor a, its positive p (an
obfuscated variant or an annotated plagiarised copy) and one mined hard negative h (an independent
solution to the same problem). InfoNCE over a batch of B examples:

    L = CE( a_i . [p_1..p_B, h_1..h_B] / tau , i )   (+ the symmetric p -> a term over anchors)

so every other positive in the batch is an in-batch negative and h_i is the hard one.
Validation scores are the actual semantic feature, `sem_sim` over function chunks.
"""

from __future__ import annotations

import json
import math
import random
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from codeplag.data import Pair, Program
from codeplag.types import Language

from .chunking import chunk_source


@dataclass
class Example:
    anchor: str
    positive: str
    hard_negative: str | None


def clean_program(prog: Program) -> str:
    """Whole program without comments, as the encoder sees it during training."""
    chunks = chunk_source(prog.source, Language(prog.language), max_tokens=10**9)
    return "\n".join(c.text for c in chunks) or prog.source


def mine_examples(programs: dict[str, Program], pairs: list[Pair], split: str, rng: random.Random) -> list[Example]:
    """Positives of `split`, each with one hard negative: a program of the same problem from another family."""
    by_problem: dict[str, list[Program]] = defaultdict(list)
    for p in programs.values():
        by_problem[p.problem_id].append(p)
    out = []
    for pair in pairs:
        if pair.split != split or pair.label != 1:
            continue
        a, b = programs[pair.a], programs[pair.b]
        families = {a.family_id, b.family_id}
        pool = [p for p in by_problem[a.problem_id] if p.family_id not in families]
        out.append(Example(a.id, b.id, rng.choice(pool).id if pool else None))
    return out


# ------------------------------------------------------------------------------------------- metrics
def roc_auc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Area under the ROC curve via the Mann-Whitney U statistic (ties count half)."""
    pos, neg = scores[labels == 1], scores[labels == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    ranks = np.empty(len(order))
    allv = np.concatenate([pos, neg])[order]
    i = 0
    while i < len(allv):  # average ranks over ties
        j = i
        while j + 1 < len(allv) and allv[j + 1] == allv[i]:
            j += 1
        ranks[order[i : j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def evaluate(score_fn: Callable[[list[Pair]], np.ndarray], pairs: list[Pair], recall: float = 0.9) -> dict:
    """ROC-AUC overall and against hard negatives only; hard-negative false-positive rate at the
    threshold that keeps `recall` of the positives."""
    scores = score_fn(pairs)
    labels = np.array([p.label for p in pairs])
    kinds = np.array([p.kind for p in pairs])
    pos = scores[labels == 1]
    threshold = float(np.quantile(pos, 1 - recall)) if len(pos) else float("nan")
    hard = kinds == "hard_negative"
    keep = (labels == 1) | hard
    result = {
        "pairs": len(pairs),
        "roc_auc": roc_auc(scores, labels),
        "roc_auc_vs_hard": roc_auc(scores[keep], labels[keep]),
        f"threshold_at_recall_{recall}": threshold,
        f"hard_negative_fpr_at_recall_{recall}": float((scores[hard] >= threshold).mean()) if hard.any() else float("nan"),
        f"easy_negative_fpr_at_recall_{recall}": float((scores[kinds == "easy_negative"] >= threshold).mean())
        if (kinds == "easy_negative").any() else float("nan"),
        "mean_score_by_kind": {k: float(scores[kinds == k].mean()) for k in sorted(set(kinds))},
    }
    return result


def chunk_scorer(encoder, programs: dict[str, Program], max_tokens: int | None = None, overlap: int = 64):
    """score_fn computing sem_sim from function chunks, embedding each program once."""
    from .similarity import SemanticProfile, score_pair

    def score(pairs: list[Pair]) -> np.ndarray:
        ids = sorted({x for p in pairs for x in (p.a, p.b)})
        chunk_lists = [chunk_source(programs[i].source, programs[i].language, 0, encoder.count_tokens,
                                    max_tokens or encoder.max_tokens, overlap) or [] for i in ids]
        flat = [c.text for cl in chunk_lists for c in cl]
        vecs = encoder.embed(flat)
        profiles, pos = {}, 0
        for i, cl in zip(ids, chunk_lists):
            profiles[i] = SemanticProfile(cl, vecs[pos : pos + len(cl)])
            pos += len(cl)
        return np.array([score_pair(profiles[p.a], profiles[p.b], top_k=0)[0]["sem_sim"] for p in pairs])

    return score


# ------------------------------------------------------------------------------------------ training
@dataclass
class TrainConfig:
    epochs: int = 3
    batch_pairs: int = 16
    lr: float = 2e-5
    warmup: float = 0.1
    weight_decay: float = 0.01
    temperature: float = 0.05
    max_tokens: int = 256
    patience: int = 1
    seed: int = 0
    log_every: int = 10
    max_steps_per_epoch: int | None = None
    freeze_layers: int = 6  # embeddings + this many lower transformer layers stay fixed (memory, speed)
    extra: dict = field(default_factory=dict)


def info_nce(torch, a, p, h, temperature: float):
    """a, p: (B, d); h: (B', d) hard negatives (B' may be 0). Rows are l2-normalised."""
    cands = torch.cat([p, h]) if h is not None and len(h) else p
    target = torch.arange(len(a), device=a.device)
    loss_a = torch.nn.functional.cross_entropy(a @ cands.T / temperature, target)
    loss_p = torch.nn.functional.cross_entropy(p @ a.T / temperature, target)
    return (loss_a + loss_p) / 2


def train(encoder, programs: dict[str, Program], train_examples: list[Example], val_pairs: list[Pair],
          config: TrainConfig, out_dir: Path, log: Callable[[dict], None] = print) -> dict:
    torch = encoder._torch
    rng = random.Random(config.seed)
    torch.manual_seed(config.seed)
    texts: dict[str, str] = {}

    def text(pid: str) -> str:
        if pid not in texts:
            texts[pid] = clean_program(programs[pid])
        return texts[pid]

    model = encoder.model
    if config.freeze_layers:
        for prm in model.embeddings.parameters():
            prm.requires_grad = False
        for layer in model.encoder.layer[: config.freeze_layers]:
            for prm in layer.parameters():
                prm.requires_grad = False
    model.gradient_checkpointing_enable()
    full_max = encoder.max_tokens
    steps_per_epoch = math.ceil(len(train_examples) / config.batch_pairs)
    if config.max_steps_per_epoch:
        steps_per_epoch = min(steps_per_epoch, config.max_steps_per_epoch)
    total = steps_per_epoch * config.epochs
    warmup = max(1, int(total * config.warmup))
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=config.lr,
                                  weight_decay=config.weight_decay)
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda s: min((s + 1) / warmup, max(0.0, (total - s) / max(1, total - warmup))))
    score_fn = chunk_scorer(encoder, programs)

    def validate() -> dict:
        model.eval()
        encoder.max_tokens = full_max
        metrics = evaluate(score_fn, val_pairs)
        encoder.max_tokens = config.max_tokens
        return metrics

    history = []
    best = validate()
    best["epoch"] = 0
    log({"event": "validation", **best})
    history.append(best)
    bad_epochs, step = 0, 0
    for epoch in range(1, config.epochs + 1):
        model.train()
        encoder.max_tokens = config.max_tokens
        order = train_examples[:]
        rng.shuffle(order)
        start, running = time.perf_counter(), []
        for b in range(steps_per_epoch):
            batch = order[b * config.batch_pairs : (b + 1) * config.batch_pairs]
            # No duplicate programs in one batch: they would be false in-batch negatives.
            seen: set[str] = set()
            clean = []
            for ex in batch:
                ids = {ex.anchor, ex.positive}
                if not ids & seen:
                    clean.append(ex)
                    seen |= ids
            a = encoder.forward([text(ex.anchor) for ex in clean])
            p = encoder.forward([text(ex.positive) for ex in clean])
            hard = [ex.hard_negative for ex in clean if ex.hard_negative and ex.hard_negative not in seen]
            h = encoder.forward([text(x) for x in hard]) if hard else None
            loss = info_nce(torch, a, p, h, config.temperature)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            step += 1
            running.append(float(loss))
            if step % config.log_every == 0:
                log({"event": "train", "epoch": epoch, "step": step, "of": total,
                     "loss": float(np.mean(running[-config.log_every:])), "lr": scheduler.get_last_lr()[0],
                     "seconds": round(time.perf_counter() - start, 1)})
        metrics = validate()
        metrics.update(epoch=epoch, train_loss=float(np.mean(running)), epoch_seconds=round(time.perf_counter() - start))
        log({"event": "validation", **metrics})
        history.append(metrics)
        if metrics["roc_auc"] > best["roc_auc"]:
            best, bad_epochs = metrics, 0
            encoder.save(out_dir)
            log({"event": "saved", "epoch": epoch, "path": str(out_dir)})
        else:
            bad_epochs += 1
            if bad_epochs >= config.patience:
                log({"event": "early_stop", "epoch": epoch})
                break
    encoder.max_tokens = full_max
    model.gradient_checkpointing_disable()
    model.eval()
    return {"best": best, "history": history}


def write_model_card(out_dir: Path, config: TrainConfig, base_model: str, data_summary: dict, result: dict,
                     baseline: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "training.json").write_text(json.dumps(
        {"base_model": base_model, "config": config.__dict__, "data": data_summary, "baseline_val": baseline,
         **result}, indent=2, default=str))
