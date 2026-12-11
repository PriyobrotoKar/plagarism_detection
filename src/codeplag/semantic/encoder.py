"""Code encoder: UniXcoder (default) or any Hugging Face encoder, mean-pooled and l2-normalised.

UniXcoder is used as its authors use it for code search / clone detection: input
`<s> <encoder-only> </s> code </s>`, embedding = mean of the last hidden states over real tokens.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np

DEFAULT_MODEL = "microsoft/unixcoder-base"


def pick_device(device: str = "auto") -> str:
    import torch

    if device != "auto":
        return device
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


class Encoder:
    def __init__(self, model: str | Path = DEFAULT_MODEL, device: str = "auto", max_tokens: int = 512,
                 batch_size: int = 16) -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.name = str(model)
        self.device = pick_device(device)
        self.tokenizer = AutoTokenizer.from_pretrained(self.name)
        self.model = AutoModel.from_pretrained(self.name).to(self.device)
        self.model.eval()
        self.max_tokens = min(max_tokens, self.model.config.max_position_embeddings - 2)
        self.batch_size = batch_size
        mode = self.tokenizer.convert_tokens_to_ids("<encoder-only>")
        self._mode_id = mode if mode != self.tokenizer.unk_token_id else None
        self._torch = torch
        # Identifies the weights for the embedding cache: name plus a hash of a few parameter values.
        first = next(self.model.parameters()).detach().flatten()[:256].float().cpu().numpy()
        self.fingerprint = f"{self.name}:{hashlib.sha256(first.tobytes()).hexdigest()[:12]}"

    # ------------------------------------------------------------------------------------------ input
    def count_tokens(self, text: str) -> int:
        return len(self.tokenizer.tokenize(text))

    def _ids(self, text: str) -> list[int]:
        t = self.tokenizer
        prefix = [t.cls_token_id] + ([self._mode_id, t.sep_token_id] if self._mode_id is not None else [])
        room = self.max_tokens - len(prefix) - 1
        ids: list[int] = t.convert_tokens_to_ids(t.tokenize(text)[:room])  # type: ignore[assignment]  # list in, list out
        return prefix + ids + [t.sep_token_id]

    def batch_inputs(self, texts: list[str]):
        torch = self._torch
        ids = [self._ids(x) for x in texts]
        width = max(len(i) for i in ids)
        pad = self.tokenizer.pad_token_id
        input_ids = torch.full((len(ids), width), pad, dtype=torch.long)
        mask = torch.zeros((len(ids), width), dtype=torch.long)
        for row, seq in enumerate(ids):
            input_ids[row, : len(seq)] = torch.tensor(seq)
            mask[row, : len(seq)] = 1
        return input_ids.to(self.device), mask.to(self.device)

    # ---------------------------------------------------------------------------------------- forward
    def forward(self, texts: list[str]):
        """Normalised embeddings as a tensor (keeps gradients: used by fine-tuning)."""
        torch = self._torch
        input_ids, mask = self.batch_inputs(texts)
        hidden = self.model(input_ids=input_ids, attention_mask=mask).last_hidden_state
        m = mask.unsqueeze(-1).to(hidden.dtype)
        pooled = (hidden * m).sum(1) / m.sum(1).clamp(min=1)
        return torch.nn.functional.normalize(pooled, dim=-1)

    def embed(self, texts: list[str]) -> np.ndarray:
        """(n, d) float32 array of l2-normalised embeddings. Batches are length-sorted to limit padding."""
        if not texts:
            return np.zeros((0, self.model.config.hidden_size), dtype=np.float32)
        order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
        out = np.zeros((len(texts), self.model.config.hidden_size), dtype=np.float32)
        with self._torch.inference_mode():
            for start in range(0, len(order), self.batch_size):
                idx = order[start : start + self.batch_size]
                out[idx] = self.forward([texts[i] for i in idx]).float().cpu().numpy()
        return out

    def save(self, path: str | Path) -> None:
        self.model.save_pretrained(path)
        self.tokenizer.save_pretrained(path)
