"""FastAPI application: `uvicorn app.main:app --app-dir backend` (OpenAPI docs at /docs)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from codeplag import __version__

from .db import Base, make_engine, make_sessionmaker
from .jobs import make_runner, pending
from .models import Analysis
from .routes import analyses, courses, pairs
from .settings import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings.storage_dir.mkdir(parents=True, exist_ok=True)
        engine = make_engine(settings.database_url)
        Base.metadata.create_all(engine)
        app.state.settings = settings
        app.state.sessionmaker = make_sessionmaker(engine)
        app.state.runner = make_runner(settings, app.state.sessionmaker)
        if settings.job_backend == "thread":  # jobs interrupted by a restart are re-queued
            for analysis_id in pending(app.state.sessionmaker):
                with app.state.sessionmaker() as db:
                    a = db.get(Analysis, analysis_id)
                    a.status, a.progress, a.message = "queued", 0.0, "re-queued after restart"
                    db.commit()
                app.state.runner.submit(analysis_id)
        yield
        app.state.runner.shutdown()
        engine.dispose()

    app = FastAPI(title="codeplag", version=__version__, lifespan=lifespan,
                  description="Hybrid source-code plagiarism detection. Results are evidence for human review, "
                              "not verdicts.")
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    app.include_router(analyses.router)
    app.include_router(analyses.public_router)
    app.include_router(pairs.router)
    app.include_router(courses.router)

    @app.get("/health", tags=["meta"])
    def health():
        return {"status": "ok", "version": __version__, "job_backend": settings.job_backend}

    return app


app = create_app()
