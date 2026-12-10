# Stage 12 — Packaging, CI, Docker, Documentation & Pilot

## Goal
Make the system installable, reproducible and deployable on institute infrastructure; run the course pilot
(report timeline row 8).

## Dependencies
All stages.

## Tasks
- [ ] GitHub Actions: lint (ruff), type-check (mypy), pytest on every push.
- [ ] `Dockerfile` (CPU inference image) and `docker-compose.yml` (api, worker, redis, postgres, frontend).
- [ ] Model artefacts download script / release assets.
- [ ] Documentation: installation, CLI usage, API reference, model card, dataset card, privacy notes.
- [ ] Pilot with one course: collect instructor feedback on flagged pairs.
- [ ] Final report chapters (Implementation & Results) and paper updated with real numbers.

## Acceptance criteria
- `docker compose up` on a fresh Linux machine gives a working dashboard.
- CI is green; tagged `v1.0.0` release.
