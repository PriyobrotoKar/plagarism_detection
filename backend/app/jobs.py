"""Running an analysis: load the upload, run the pipeline, store results. Dispatched to a thread pool
(development, tests) or to Celery workers (production: CODEPLAG_JOB_BACKEND=celery)."""

from __future__ import annotations

import datetime as dt
import shutil
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import select

from .models import Analysis, ClusterRow, PairResult, SubmissionRow

if TYPE_CHECKING:  # torch is imported lazily, on the first analysis
    from codeplag.pipeline import Pipeline

# Rough share of the run time per stage, for the progress bar.
STAGE_PROGRESS = {"preprocess": 0.1, "lexical": 0.2, "structural": 0.4, "semantic": 0.8, "fusion": 0.85,
                  "clustering": 0.9, "archive": 0.92, "report": 0.95}
_pipelines: dict[tuple, Pipeline] = {}
_lock = threading.Lock()


def analysis_dir(settings, analysis_id: str) -> Path:
    return settings.storage_dir / "analyses" / analysis_id


def archive_path(settings, assignment_id: str) -> Path:
    return settings.storage_dir / "assignments" / assignment_id / "archive.idx"


def _pipeline(settings, semantic: bool, log):
    """One pipeline (and encoder) per worker process and setting: the encoder takes seconds to load."""
    from codeplag.pipeline import DEFAULT_FUSION, Pipeline

    key = (semantic, settings.encoder, settings.fusion_dir)
    with _lock:
        if key not in _pipelines:
            _pipelines[key] = Pipeline(semantic=semantic, encoder_path=settings.encoder,
                                       fusion_dir=settings.fusion_dir or DEFAULT_FUSION)
    pipe = _pipelines[key]
    pipe.log = log
    return pipe


def run_analysis(settings, sessionmaker, analysis_id: str) -> None:
    from codeplag.lexical.lsh import ArchiveIndex
    from codeplag.pipeline import index_archive
    from codeplag.preprocess import load_submissions, load_template

    with sessionmaker() as db:
        analysis = db.get(Analysis, analysis_id)
        if analysis is None:
            return
        analysis.status, analysis.message, analysis.progress = "running", "loading submissions", 0.02
        db.commit()
        opts = dict(analysis.settings)
        lang, assignment_id = analysis.language, analysis.assignment_id

    def update(**fields) -> None:
        with sessionmaker() as db:
            a = db.get(Analysis, analysis_id)
            if a is not None:
                for k, v in fields.items():
                    setattr(a, k, v)
                db.commit()

    def log(msg: str) -> None:
        stage = msg.split(":", 1)[0]
        if stage in STAGE_PROGRESS:
            update(progress=STAGE_PROGRESS[stage], message=f"finished {stage}")
        else:
            update(message=msg[:500])

    try:
        root = analysis_dir(settings, analysis_id)
        subs = load_submissions(root / "upload.zip", lang)
        if len(subs) < 2:
            raise ValueError(f"found {len(subs)} submission(s) with recognised source files; need at least 2")
        template = load_template(root / "template.zip", lang or subs[0].language.value) if (root / "template.zip").exists() else None
        archive = None
        if opts.get("archive") and assignment_id and archive_path(settings, assignment_id).exists():
            archive = ArchiveIndex.load(archive_path(settings, assignment_id))
        update(n_submissions=len(subs), message="analysing")
        result = _pipeline(settings, bool(opts.get("semantic", settings.semantic_default)), log).run(subs, template, archive)
        result.write(root / "report")
        report = result.report
        with sessionmaker() as db:
            a = db.get(Analysis, analysis_id)
            if a is None:  # deleted while running
                shutil.rmtree(root, ignore_errors=True)
                return
            norm = {s.submission.id: s for s in result.cohort.submissions}
            for s in subs:
                n = norm.get(s.id)
                db.add(SubmissionRow(analysis_id=analysis_id, name=s.id, language=s.language.value,
                                     files=[{"name": f.path.as_posix(), "text": f.text} for f in s.files],
                                     tokens=len(n.tokens) if n else 0, trivial=bool(n and n.trivial)))
            for p in [*report.pairs, *report.archive_matches]:
                db.add(PairResult(analysis_id=analysis_id, a=p.a, b=p.b, probability=p.probability, flagged=p.flagged,
                                  archive=p.archive, features=p.features,
                                  evidence=p.model_dump(include={"percentiles", "shap", "top_drivers", "regions"})))
            for c in report.clusters:
                db.add(ClusterRow(analysis_id=analysis_id, number=c.id, members=c.members, edges=[list(e) for e in c.edges],
                                  mean_probability=c.mean_probability, density=c.density, source=c.source,
                                  source_reason=c.source_reason))
            a.status, a.progress, a.message = "done", 1.0, ""
            a.n_candidates, a.n_flagged = report.n_candidates, sum(p.flagged for p in report.pairs)
            a.threshold, a.model, a.timings = report.threshold, report.model, report.timings
            a.finished = dt.datetime.now(dt.UTC)
            db.commit()
        if opts.get("archive") and assignment_id:  # this cohort becomes part of the archive for later runs
            path = archive_path(settings, assignment_id)
            path.parent.mkdir(parents=True, exist_ok=True)
            existing = ArchiveIndex.load(path) if path.exists() else None
            index_archive(subs, path, existing=existing, prefix=f"{analysis_id}/")
    except Exception as exc:  # noqa: BLE001 - any failure is reported on the analysis
        update(status="failed", message=f"{type(exc).__name__}: {exc}"[:2000],
               finished=dt.datetime.now(dt.UTC))
        traceback.print_exc()


class ThreadRunner:
    def __init__(self, settings, sessionmaker) -> None:
        self.settings, self.sessionmaker = settings, sessionmaker
        self.pool = ThreadPoolExecutor(max_workers=settings.workers, thread_name_prefix="codeplag-job")

    def submit(self, analysis_id: str):
        return self.pool.submit(run_analysis, self.settings, self.sessionmaker, analysis_id)

    def shutdown(self) -> None:
        self.pool.shutdown(wait=True)


class CeleryRunner:
    def __init__(self, settings) -> None:
        self.settings = settings

    def submit(self, analysis_id: str):
        from .worker import analyse

        return analyse.delay(analysis_id)

    def shutdown(self) -> None:
        pass


def make_runner(settings, sessionmaker):
    return CeleryRunner(settings) if settings.job_backend == "celery" else ThreadRunner(settings, sessionmaker)


def pending(sessionmaker) -> list[str]:
    with sessionmaker() as db:
        return list(db.scalars(select(Analysis.id).where(Analysis.status.in_(["queued", "running"]))))
