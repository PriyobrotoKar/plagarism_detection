# Using codeplag

Three ways in: the **CLI** (one cohort, one report folder), the **web dashboard** (instructors, many
analyses, decisions) and the **HTTP API** behind it. All of them run the same `codeplag.pipeline.Pipeline`.

## Install

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[parse,ml,semantic]"    # detector + CLI
pip install -e ".[api,dev]"              # + API server and tests
```

Trained models are looked up in `models/` (or `CODEPLAG_MODELS_DIR`):

| directory | what | without it |
|---|---|---|
| `models/unixcoder-codeplag/` | contrastively fine-tuned UniXcoder (Stage 05) | pre-trained `microsoft/unixcoder-base` from Hugging Face |
| `models/fusion/` | calibrated XGBoost bundle (Stage 06) | uncalibrated weighted average of the four similarity scores (the report says so) |

They are not in git (≈500 MB). Rebuild them with [reproduce.md](reproduce.md), or copy the folders from
a release.

## Submissions format

A ZIP or a directory, either **flat** (one file per student: `alice.c`, `bob.c`) or **one folder per
student** (`alice/main.c`, `alice/util.h`, …). Languages: C, C++, Java, Python (detected from the
extension, or forced with `--lang`). An optional **template** (starter code handed out by the
instructor) is removed from every submission before comparison.

## CLI

```bash
codeplag analyze submissions.zip --template starter/ --out report/
open report/index.html                        # ranked pairs, groups, per-pair evidence pages
codeplag analyze subs/ --no-semantic          # lexical + structural only (fast on any CPU)
codeplag compare a.c b.c                      # every signal for one pair, with SHAP drivers
codeplag compare a.c b.c --json
codeplag index-archive last_year.zip --archive archive.idx --prefix 2025/
codeplag analyze subs/ --archive archive.idx  # also compare against past years (fingerprints only)
codeplag obfuscate prog.c --transforms T2 T6 --count 2 --check   # the Stage 03 toolkit
```

`report/results.json` holds every candidate pair with its features, probability, SHAP contributions and
matching regions; `report/index.html` and `report/pairs/N.html` are self-contained (no network access).

## Web dashboard and API

Development (two terminals):

```bash
CODEPLAG_DEV_NO_AUTH=1 uvicorn app.main:app --app-dir backend --port 8000
cd frontend && npm install && npm run dev        # http://localhost:5173 (Node 22)
```

`CODEPLAG_API=http://localhost:8080/api npm run dev` points the dev server at the Docker stack instead.

Production: `docker compose up --build` (API, Celery worker, Redis, Postgres, nginx serving the
dashboard on port 8080). Put `CODEPLAG_API_TOKENS=token1,token2` in `.env`; the dashboard asks for
one in a sign-in dialog and keeps it in the browser. Trained models are mounted read-only from `./models`.

Settings (environment variables):

| variable | default | |
|---|---|---|
| `CODEPLAG_API_TOKENS` | – | comma-separated bearer tokens; requests without one get 401 |
| `CODEPLAG_DEV_NO_AUTH` | `0` | `1` disables auth (local development only) |
| `CODEPLAG_STORAGE_DIR` | `storage` | uploads, reports, archive indexes, SQLite database |
| `CODEPLAG_DATABASE_URL` | SQLite in storage | e.g. `postgresql+psycopg://user:pw@host/db` |
| `CODEPLAG_JOB_BACKEND` | `thread` | `celery` to run analyses on workers (`CODEPLAG_BROKER_URL`) |
| `CODEPLAG_SEMANTIC` | `1` | default for the semantic stage (each upload can override) |
| `CODEPLAG_MAX_UPLOAD_MB` | `200` | |
| `CODEPLAG_MODELS_DIR`, `CODEPLAG_ENCODER`, `CODEPLAG_FUSION_DIR` | `models/…` | model locations |

### API reference

Interactive OpenAPI docs are served at `/docs`. All endpoints except `/health` need
`Authorization: Bearer <token>`, except signed report links (below).

| method & path | |
|---|---|
| `POST /courses`, `GET /courses` | courses |
| `POST /courses/{id}/assignments`, `GET /courses/{id}/assignments` | assignments (an assignment owns an archive) |
| `POST /analyses` | multipart: `submissions` (ZIP), optional `template` (ZIP), `language`, `name`, `assignment_id`, `semantic`, `archive` → 202 with the queued analysis |
| `GET /analyses`, `GET /analyses/{id}` | status, progress, counts, threshold, model, timings |
| `GET /analyses/{id}/pairs?sort=prob&flagged=&archive=&limit=&offset=` | ranked pairs with features and latest decision |
| `GET /analyses/{id}/histogram`, `/clusters`, `/submissions` | overview data |
| `GET /analyses/{id}/report/{path}` | the static HTML report and `results.json` |
| `POST /analyses/{id}/report-link` | a link to the HTML report that works without a token for one hour (what the dashboard opens) |
| `DELETE /analyses/{id}` | deletes uploads, results and decisions |
| `GET /pairs/{id}` | full evidence + both submissions' code |
| `POST /pairs/{id}/decision` | `{"decision": "confirmed" | "dismissed", "note": ""}` |
| `GET /decisions/export` | JSON lines of labelled pairs (latest decision) with features, for retraining |

## Reading the scores

* **Probability** (with a trained fusion model): calibrated probability that the pair is plagiarised,
  learnt from the training data described in [`data/README.md`](../data/README.md). Pairs at or above
  the threshold (chosen for F0.5 on validation, i.e. precision-weighted) are *flagged*.
* **Signals**: lexical (winnowing fingerprints, IDF-weighted against the cohort, so shared boilerplate
  counts little), GST token tiling, AST subtree overlap, control-flow skeleton, semantic (encoder
  cosine over functions). Each comes with its percentile in this cohort.
* **SHAP drivers**: which features pushed this pair's score up or down.
* **Groups**: Louvain communities of flagged pairs; the "likely source" is a hint (earliest timestamp,
  or the member whose code the others contain most), never a finding.

Every view carries the same reminder: similarity is evidence for an instructor to review, not a
verdict. Short or tightly specified assignments produce legitimately similar code.
