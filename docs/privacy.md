# Privacy and data handling

Student code is personal data. What the system keeps, where, and for how long:

| data | where | retention |
|---|---|---|
| uploaded ZIPs, analysis results, decisions | `CODEPLAG_STORAGE_DIR` and the database | until the analysis is deleted (`DELETE /analyses/{id}`, the dashboard's *delete*): uploads, results, evidence and decisions are all removed |
| archive (past cohorts) | `storage/assignments/<id>/archive.idx` | winnowing fingerprints and MinHash signatures only, **no source code**; delete the file to forget an assignment's history |
| embedding cache (CLI `--cache`) | the file you name | vectors only |
| exported decisions | wherever you save them | features and labels, no code |

* Nothing is sent to external services. The encoder runs locally; the only network access is the
  one-time download of the pre-trained model from Hugging Face if no local model is present.
* The HTML reports are self-contained files (no CDN, fonts or trackers); the dashboard bundles its
  editor (Monaco) for the same reason.
* Access to the API needs an instructor token; tokens are compared in constant time and are never
  logged. Use HTTPS in front of the deployment (e.g. the institute's reverse proxy).
* `scripts/anonymise_submissions.py` replaces names and roll numbers in identifiers, comments and
  file names before code is used for research or shared outside the course.
* Research datasets (IR-Plag, BigCloneBench, POJ-104) are public and stay in `data/raw/` (git-ignored).

Results are **evidence for academic review, not verdicts**: institute procedure (student hearing,
instructor judgement) applies to every flagged pair.
