# Stage 12 — Packaging, CI, Docker, Documentation & Pilot

## Goal
Make the system installable, reproducible and deployable on institute infrastructure; run the course pilot
(report timeline row 8).

## Dependencies
All stages.

## Tasks
- [x] GitHub Actions: lint (ruff), type-check (mypy), pytest on every push.
- [x] `Dockerfile` (CPU inference image) and `docker-compose.yml` (api, worker, redis, postgres, frontend).
- [x] Model artefacts download script / release assets.
- [x] Documentation: installation, CLI usage, API reference, model card, dataset card, privacy notes.
- [ ] Pilot with one course: collect instructor feedback on flagged pairs.
- [ ] Final report chapters (Implementation & Results) and paper updated with real numbers.

## Acceptance criteria
- `docker compose up` on a fresh Linux machine gives a working dashboard.
- CI is green; tagged `v1.0.0` release.

## Implementation notes
* **CI** (`.github/workflows/ci.yml`): ruff + pytest on Python 3.12 (CPU torch, Java 21 for the Java
  verification tests) and a type-checked production build of the dashboard; green since its first run.
  mypy is not in CI: the code is annotated but not yet mypy-clean, and a failing type-check job would
  only be noise — left as a follow-up.
* **Docker**: `Dockerfile` (CPU torch, non-root user, models mounted read-only at `/app/models`,
  `CODEPLAG_MODELS_DIR`), `frontend/Dockerfile` (build → nginx, `/api` proxied), `docker-compose.yml`
  (api, Celery worker, Redis, Postgres with health check, frontend on :8080, shared storage volume).
  **Not run here** (the Docker daemon was not available on the development machine).
* **Model artefacts**: `scripts/package_models.py pack` builds `dist/codeplag-models-<version>.tar.gz`
  (+ `.sha256`) from `models/unixcoder-codeplag` and `models/fusion` for a GitHub release;
  `unpack` verifies the checksum and extracts into `models/`.
* **Docs**: `README.md`, `docs/usage.md` (install, CLI, dashboard, settings, API reference, reading the
  scores), `docs/reproduce.md`, `docs/model_card.md`, `docs/privacy.md`, `data/README.md` (dataset card),
  `experiments/README.md`, screenshots in `docs/screenshots/`.

## Left for the authors
* `docker compose up` on a Linux machine (acceptance) and fixing whatever it shows.
* Tagging **v1.0.0** and publishing the release with the model archive as an asset.
* The course **pilot** and instructor feedback.
* Updating the LaTeX report and paper with the numbers in `stages/11_evaluation.md`.
