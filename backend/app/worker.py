"""Celery worker: `celery -A app.worker worker` (with CODEPLAG_JOB_BACKEND=celery on the API too)."""

from __future__ import annotations

from celery import Celery

from .db import Base, make_engine, make_sessionmaker
from .jobs import run_analysis
from .settings import Settings

settings = Settings()
celery = Celery("codeplag", broker=settings.broker_url)
celery.conf.update(task_acks_late=True, worker_prefetch_multiplier=1)
_engine = make_engine(settings.database_url)
Base.metadata.create_all(_engine)
_sessionmaker = make_sessionmaker(_engine)


@celery.task(name="codeplag.analyse")
def analyse(analysis_id: str) -> None:
    run_analysis(settings, _sessionmaker, analysis_id)
