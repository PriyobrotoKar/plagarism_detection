"""Tunable hyper-parameters. Defaults follow the project report; tune on the validation split."""

from __future__ import annotations

from pydantic import BaseModel


class PreprocessConfig(BaseModel):
    min_tokens: int = 50  # trivial-submission threshold
    template_k: int = 12  # k-gram length used to match instructor template code
    keep_library_calls: bool = True


class LexicalConfig(BaseModel):
    k: int = 20  # k-gram size (report: 15-25)
    w: int = 6  # winnowing window (report: 4-8)
    lsh_bands: int = 32  # b
    lsh_rows: int = 4  # r  -> threshold ~ (1/b)^(1/r)
    exact_all_pairs_max_n: int = 500
    candidate_min_score: float = 0.05
    candidate_top_k: int = 2000  # floor on candidates kept regardless of score ...
    candidate_top_k_per_submission: int = 5  # ... raised to this many per submission for large cohorts
    min_docs_for_idf: int = 10  # below this cohort size all IDF weights are 1 (plain Jaccard)


class StructuralConfig(BaseModel):
    gst_min_match: int = 9  # L_min
    gst_initial_search: int = 20  # first RKR search length s
    ast_min_height: int = 3  # h_min


class SemanticConfig(BaseModel):
    model_name: str = "microsoft/unixcoder-base"
    max_tokens: int = 512
    chunk_overlap: int = 64
    batch_size: int = 16
    device: str = "auto"
    # contrastive fine-tuning
    lr: float = 2e-5
    train_batch_pairs: int = 32
    temperature: float = 0.05
    epochs: int = 4


class FusionConfig(BaseModel):
    model_dir: str = "models/fusion"
    report_threshold: float = 0.5  # overwritten by F0.5-optimal threshold when a model is loaded


class Config(BaseModel):
    preprocess: PreprocessConfig = PreprocessConfig()
    lexical: LexicalConfig = LexicalConfig()
    structural: StructuralConfig = StructuralConfig()
    semantic: SemanticConfig = SemanticConfig()
    fusion: FusionConfig = FusionConfig()
