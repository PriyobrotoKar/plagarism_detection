"""Settings from environment variables (prefix CODEPLAG_)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str = "") -> str:
    return os.environ.get(f"CODEPLAG_{name}", default)


@dataclass
class Settings:
    storage_dir: Path = field(default_factory=lambda: Path(_env("STORAGE_DIR", "storage")).resolve())
    database_url: str = field(default_factory=lambda: _env("DATABASE_URL", ""))
    # Comma-separated bearer tokens of instructors. Empty -> every request is refused unless
    # CODEPLAG_DEV_NO_AUTH=1 (local development only).
    api_tokens: tuple[str, ...] = field(default_factory=lambda: tuple(t for t in _env("API_TOKENS").split(",") if t))
    dev_no_auth: bool = field(default_factory=lambda: _env("DEV_NO_AUTH") == "1")
    job_backend: str = field(default_factory=lambda: _env("JOB_BACKEND", "thread"))  # thread | celery
    broker_url: str = field(default_factory=lambda: _env("BROKER_URL", "redis://localhost:6379/0"))
    max_upload_mb: int = field(default_factory=lambda: int(_env("MAX_UPLOAD_MB", "200")))
    semantic_default: bool = field(default_factory=lambda: _env("SEMANTIC", "1") == "1")
    encoder: str | None = field(default_factory=lambda: _env("ENCODER") or None)
    fusion_dir: str | None = field(default_factory=lambda: _env("FUSION_DIR") or None)
    cors_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        o for o in _env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o))
    workers: int = field(default_factory=lambda: int(_env("WORKERS", "1")))

    def __post_init__(self) -> None:
        if not self.database_url:
            self.database_url = f"sqlite:///{self.storage_dir / 'codeplag.db'}"
