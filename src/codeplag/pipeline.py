"""End-to-end pipeline (report §System Architecture):

    preprocess -> lexical candidates -> structural -> semantic -> fusion (+SHAP) -> clustering -> report

    result = Pipeline().run(load_submissions("subs.zip"), template=load_template("starter/"))
    result.write("report/")          # results.json + index.html + pairs/*.html
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from codeplag.cluster import Cluster, find_clusters
from codeplag.config import Config
from codeplag.fusion import add_context_features, add_percentiles, cohort_sem_mean, load_model
from codeplag.lexical.candidates import LexicalResult, fingerprint_submission, generate_candidates
from codeplag.lexical.lsh import ArchiveIndex
from codeplag.lexical.similarity import candidate_score
from codeplag.preprocess import Cohort, preprocess_cohort
from codeplag.report import Report, build_report, write_html
from codeplag.structural import score as structural
from codeplag.types import PairScore, Submission

ROOT = Path(__file__).resolve().parents[2]
# Trained models: <repo>/models in a checkout, or CODEPLAG_MODELS_DIR (e.g. /app/models in Docker).
MODELS_DIR = Path(os.environ.get("CODEPLAG_MODELS_DIR") or ROOT / "models")
DEFAULT_ENCODER = MODELS_DIR / "unixcoder-codeplag"
DEFAULT_FUSION = MODELS_DIR / "fusion"


def default_encoder_path() -> str:
    """The fine-tuned encoder if it has been trained, else pre-trained UniXcoder."""
    if (DEFAULT_ENCODER / "config.json").exists():
        return str(DEFAULT_ENCODER)
    from codeplag.semantic import DEFAULT_MODEL

    return DEFAULT_MODEL


@dataclass
class AnalysisResult:
    report: Report
    cohort: Cohort
    candidates: list[PairScore]
    clusters: list[Cluster]
    lexical: LexicalResult
    timings: dict[str, float] = field(default_factory=dict)

    def write(self, out_dir: str | Path, html: bool = True) -> Path:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "results.json").write_text(self.report.model_dump_json(indent=2), encoding="utf-8")
        if html:
            write_html(self.report, {s.submission.id: s.submission for s in self.cohort.submissions}, out)
        return out


class Pipeline:
    def __init__(self, config: Config | None = None, semantic: bool = True, encoder=None,
                 encoder_path: str | None = None, fusion_dir: str | Path | None = DEFAULT_FUSION,
                 embedding_cache: str | Path | None = None, explain_top: int = 200,
                 log: Callable[[str], None] | None = None) -> None:
        self.config = config or Config()
        self.semantic = semantic
        self._encoder = encoder
        self.encoder_path = encoder_path
        self.model = load_model(fusion_dir)
        self.embedding_cache = embedding_cache
        self.explain_top = explain_top
        self.log = log or (lambda msg: None)

    @property
    def encoder(self):
        if self._encoder is None:
            from codeplag.semantic import Encoder

            path = self.encoder_path or default_encoder_path()
            self.log(f"loading encoder {path}")
            self._encoder = Encoder(path, device=self.config.semantic.device, max_tokens=self.config.semantic.max_tokens,
                                    batch_size=self.config.semantic.batch_size)
        return self._encoder

    def run(self, submissions: list[Submission], template: Submission | None = None,
            archive: ArchiveIndex | None = None) -> AnalysisResult:
        timings: dict[str, float] = {}

        def timed(name: str, fn):
            start = time.perf_counter()
            out = fn()
            timings[name] = time.perf_counter() - start
            self.log(f"{name}: {timings[name]:.1f}s")
            return out

        cfg = self.config
        cohort = timed("preprocess", lambda: preprocess_cohort(submissions, template, cfg.preprocess))
        subs = {s.submission.id: s for s in cohort.comparable}
        lexical = timed("lexical", lambda: generate_candidates(cohort, cfg.lexical))
        candidates = lexical.candidates
        self.log(f"{len(subs)} comparable submissions, {len(candidates)} candidate pairs "
                 f"(reduction {lexical.reduction_ratio:.1%})")
        struct_profiles = timed("structural", lambda: self._structural(cohort, candidates))
        cohort_sem = float("nan")
        if self.semantic and candidates:
            cohort_sem = timed("semantic", lambda: self._semantic(cohort, candidates))
        add_context_features(subs, candidates, cohort_sem)
        add_percentiles(candidates)
        timed("fusion", lambda: self._fuse(candidates))
        threshold = float(self.model.threshold)
        clusters = timed("clustering", lambda: find_clusters(
            candidates, threshold, {s.submission.id: s.submission.timestamp for s in cohort.comparable}))
        archive_pairs = timed("archive", lambda: self._archive(cohort, archive)) if archive is not None else []
        n = len(subs)
        report = timed("report", lambda: build_report(
            cohort.submissions, candidates, clusters, threshold, self.model.kind, self.model.calibrated,
            n * (n - 1) // 2, ",".join(sorted({s.submission.language.value for s in cohort.submissions})),
            struct_profiles, archive_pairs, timings=timings,
            settings={"semantic": self.semantic, "encoder": self.encoder_path if self.semantic else None,
                      "template": template is not None, "archive_size": len(archive) if archive else 0,
                      "reduction_ratio": lexical.reduction_ratio}))
        report.timings = dict(timings)
        return AnalysisResult(report, cohort, candidates, clusters, lexical, timings)

    # ------------------------------------------------------------------------------------- stages
    def _structural(self, cohort: Cohort, candidates: list[PairScore]) -> dict:
        profiles = structural.build_profiles(cohort, self.config.structural)
        structural.score_candidates(cohort, candidates, self.config.structural, profiles)
        return profiles

    def _semantic(self, cohort: Cohort, candidates: list[PairScore]) -> float:
        from codeplag.semantic import EmbeddingCache, build_profiles, score_candidates

        cache = EmbeddingCache(self.embedding_cache) if self.embedding_cache else EmbeddingCache()
        profiles = build_profiles(cohort, self.encoder, self.config.semantic, cache)
        score_candidates(cohort, candidates, self.encoder, self.config.semantic, profiles)
        if self.embedding_cache:
            cache.save()
        return cohort_sem_mean(profiles)

    def _fuse(self, candidates: list[PairScore]) -> None:
        rows = [p.features for p in candidates]
        for p, prob in zip(candidates, self.model.predict_proba(rows)):
            p.probability = float(prob)
        top = sorted(candidates, key=lambda p: -(p.probability or 0.0))[: self.explain_top]
        for p, shap in zip(top, self.model.explain([p.features for p in top])):
            p.shap = shap

    def _archive(self, cohort: Cohort, archive: ArchiveIndex) -> list[PairScore]:
        """Lexical-only matches against past years (the archive stores fingerprints, not code).
        The probability field holds the lexical candidate score."""
        pairs = []
        for s in cohort.comparable:
            fp = fingerprint_submission(s, self.config.lexical)
            for p in archive.search(s.submission.id, fp, min_score=0.3):
                p.probability = candidate_score(p.features)
                pairs.append(p)
        return pairs


def index_archive(submissions: list[Submission], path: str | Path, config: Config | None = None,
                  existing: ArchiveIndex | None = None, prefix: str = "") -> ArchiveIndex:
    """Add a cohort's fingerprints to an archive index (created if needed) and save it."""
    cfg = config or Config()
    index = existing or ArchiveIndex(cfg.lexical.k, cfg.lexical.w, cfg.lexical.lsh_bands, cfg.lexical.lsh_rows,
                                     cfg.lexical.min_docs_for_idf)
    cohort = preprocess_cohort(submissions, None, cfg.preprocess)
    for s in cohort.comparable:
        index.add(prefix + s.submission.id, fingerprint_submission(s, cfg.lexical))
    index.save(path)
    return index
