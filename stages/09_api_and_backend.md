# Stage 09 — REST API, Job Queue & Storage (service + data layers)

## Goal
Serve the pipeline to the dashboard. Implements report Fig. "Planned software architecture"
(service and data layers) and the REST API deliverable.

## Dependencies
Stage 08. Libraries: FastAPI, Celery, Redis, SQLAlchemy, PostgreSQL, S3-compatible / local storage.

## Tasks
- [x] Data model: `Course`, `Assignment`, `Analysis`, `Submission`, `PairResult`, `Cluster`, `Decision` (confirmed/dismissed).
- [x] Endpoints:
  - `POST /analyses` (upload ZIP, language, template, archive flag) → job id
  - `GET /analyses/{id}` status/progress; `GET /analyses/{id}/pairs?sort=prob`
  - `GET /analyses/{id}/clusters`; `GET /pairs/{id}` (full evidence)
  - `POST /pairs/{id}/decision` (confirm/dismiss — stored as future training labels)
  - `DELETE /analyses/{id}` (retention / deletion — report §Privacy)
- [x] Celery worker running `Pipeline.run`; Redis broker; progress updates.
- [x] Object storage for code and models; PostgreSQL for metadata/results (SQLite for dev).
- [x] Simple auth for instructors.
- [x] OpenAPI docs; API tests with `httpx`.

## Files produced
`backend/app/{main,settings,db,models,schemas,auth,jobs,worker}.py`, `backend/app/routes/*`, `backend/tests/test_api.py`, `Dockerfile`, `docker-compose.yml`

## Acceptance criteria
- Upload → job completes → results retrievable via API in an integration test (docker compose).

## Implementation notes
* FastAPI app factory `app.main.create_app(settings)`; run with `uvicorn app.main:app --app-dir backend`.
  OpenAPI docs at `/docs`. Settings come from `CODEPLAG_*` environment variables (`app/settings.py`,
  table in `docs/usage.md`).
* SQLAlchemy 2 models: `Course` → `Assignment` → `Analysis` (status queued/running/done/failed,
  progress, message, settings, counts, threshold, model, timings) → `SubmissionRow` (file texts),
  `PairResult` (features + evidence JSON), `ClusterRow`, `Decision` (confirmed/dismissed, note,
  instructor). Deleting an analysis cascades to everything and removes its storage folder.
* Jobs: `app.jobs.run_analysis` loads the ZIP, runs `Pipeline` (one cached pipeline/encoder per worker
  process), stores results, and updates progress from the pipeline's per-stage log. Two runners:
  a thread pool (default; development and tests; interrupted jobs are re-queued at start-up) and
  Celery + Redis (`CODEPLAG_JOB_BACKEND=celery`, `celery -A app.worker worker`).
* Archive per assignment: with `archive=true` an analysis is compared with the assignment's archive
  index and then added to it (fingerprints only), so the next cohort sees this one.
* Storage: uploads and reports on the local filesystem (`CODEPLAG_STORAGE_DIR`, a shared volume in
  Docker); metadata/results in SQLite (dev) or PostgreSQL (compose).
* Auth: instructor bearer tokens (`CODEPLAG_API_TOKENS`), constant-time comparison. The HTML report opens
  in a new tab through a signed link that expires after an hour and covers one analysis
  (`POST /analyses/{id}/report-link`), so tokens never appear in URLs. The instructor id stored on decisions is a hash prefix of the token.
* Extra endpoints beyond the plan: histogram, submissions, static report files, decisions export
  (JSON lines of labelled pairs with features: retraining data), courses/assignments.

## Deviations
* **No Alembic**: tables are created with `create_all` at start-up. With one schema version so far a
  migration tool adds nothing; add Alembic before the first schema change in a deployment.
* **No S3**: local/volume storage. Swapping in S3 would touch only `jobs.analysis_dir` and the report route.
* **docker compose not run here**: the Docker daemon was not running on the development machine, so the
  compose stack (api, worker, redis, postgres, nginx+dashboard) is written but untested; the same upload
  → job → results flow is covered in-process by `backend/tests/test_api.py` with the thread runner.

## Results
* `backend/tests/test_api.py` (4 tests): auth required; full flow (course, assignment, upload, job done,
  ranked pairs, histogram, clusters, evidence with code, decisions incl. re-decision and export, report
  files, path traversal refused, second run finds the first in the archive, deletion removes rows and
  files); bad uploads (not a ZIP, unknown language, no source files → failed with a clear message); UTC times.
* Manual run against the dashboard: a 23-submission Python cohort finished in 3.1 s (no semantic).
