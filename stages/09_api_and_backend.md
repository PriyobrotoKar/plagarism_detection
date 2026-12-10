# Stage 09 — REST API, Job Queue & Storage (service + data layers)

## Goal
Serve the pipeline to the dashboard. Implements report Fig. "Planned software architecture"
(service and data layers) and the REST API deliverable.

## Dependencies
Stage 08. Libraries: FastAPI, Celery, Redis, SQLAlchemy, PostgreSQL, S3-compatible / local storage.

## Tasks
- [ ] Data model: `Course`, `Assignment`, `Analysis`, `Submission`, `PairResult`, `Cluster`, `Decision` (confirmed/dismissed).
- [ ] Endpoints:
  - `POST /analyses` (upload ZIP, language, template, archive flag) → job id
  - `GET /analyses/{id}` status/progress; `GET /analyses/{id}/pairs?sort=prob`
  - `GET /analyses/{id}/clusters`; `GET /pairs/{id}` (full evidence)
  - `POST /pairs/{id}/decision` (confirm/dismiss — stored as future training labels)
  - `DELETE /analyses/{id}` (retention / deletion — report §Privacy)
- [ ] Celery worker running `Pipeline.run`; Redis broker; progress updates.
- [ ] Object storage for code and models; PostgreSQL for metadata/results (SQLite for dev).
- [ ] Simple auth for instructors.
- [ ] OpenAPI docs; API tests with `httpx`.

## Files produced
`backend/app/{main,models,schemas,routes/*,worker}.py`, `backend/alembic/`

## Acceptance criteria
- Upload → job completes → results retrievable via API in an integration test (docker compose).
