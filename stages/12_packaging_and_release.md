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
* **CI** (`.github/workflows/ci.yml`): ruff, mypy (`src/` and `backend/app/`, settings in
  `pyproject.toml`) and pytest on Python 3.12 (CPU torch, Java 21 for the Java verification tests),
  and a type-checked production build of the dashboard. Making the code mypy-clean fixed 37 findings,
  mostly missing annotations and unchecked `None` from Tree-sitter field lookups.
* **Docker**: `Dockerfile` (CPU torch, non-root user, models mounted read-only at `/app/models`,
  `CODEPLAG_MODELS_DIR`), `frontend/Dockerfile` (build → nginx, `/api` proxied), `docker-compose.yml`
  (api, Celery worker, Redis, Postgres with health check, frontend on :8080, shared storage volume).
  Verified with Docker 29.8 (Linux VM, 4 GB, 8 CPUs): all five services start; through nginx on :8080
  the dashboard signs in, a 23-submission C cohort with the semantic stage runs on the Celery worker in
  22 s with results identical to a local run, and the pair view and HTML report render. API and worker
  share one image (`codeplag:latest`, 1.9 GB). The test found one problem, now fixed: the report link
  carried the instructor token in its query string (visible in proxy logs and browser history). The API
  now issues signed links that expire after an hour and open one analysis's report
  (`POST /analyses/{id}/report-link`), and tokens are no longer accepted in URLs.
* **Model artefacts**: `scripts/package_models.py pack` builds `dist/codeplag-models-<version>.tar.gz`
  (+ `.sha256`) from `models/unixcoder-codeplag` and `models/fusion` for a GitHub release;
  `unpack` verifies the checksum and extracts into `models/`.
* **Docs**: `README.md`, `docs/usage.md` (install, CLI, dashboard, settings, API reference, reading the
  scores), `docs/reproduce.md`, `docs/model_card.md`, `docs/privacy.md`, `data/README.md` (dataset card),
  `experiments/README.md`, screenshots in `docs/screenshots/`.

## Left for the authors
* Tagging **v1.0.0** and publishing the release with the model archive as an asset.
* The course **pilot** and instructor feedback.
* Updating the LaTeX report and paper with the numbers in `stages/11_evaluation.md`.
