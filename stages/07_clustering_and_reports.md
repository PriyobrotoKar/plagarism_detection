# Stage 07 — Collusion Clustering & Explainable Reports (`codeplag.cluster`, `codeplag.report`)

## Goal
Move from isolated pairs to collusion groups, and give instructors verifiable evidence for every alert.
Implements report §"Cohort-Level Collusion Detection", §"Explainability" and objectives **O6**, **O7**.

## Dependencies
Stage 06 (probabilities, SHAP), Stage 04 (tiles), Stage 05 (function matches). Library: `networkx`.

## Tasks
### Clustering
- [x] Build weighted graph: vertices = submissions, edge if calibrated `p_ab` > reporting threshold.
- [x] Louvain community detection (`networkx.community.louvain_communities`).
- [x] Per-group: members, internal edge weights, likely **source** (highest containment in others, or earliest timestamp).
- [x] Archive matches reported separately.

### Reports
- [x] JSON report schema (pairs, scores, percentiles, SHAP, matches, clusters) — single source for CLI, API and UI.
- [x] Static HTML report (Jinja2): side-by-side **original** code with GST tiles / AST matches highlighted in matching colours.
- [x] Per-signal scores + cohort percentiles; SHAP bar chart.
- [x] For semantic-only matches: top function pairs by chunk similarity.
- [x] Disclaimer on every report: high score ≠ proof; requires human review (report §Ethics).

## Files produced
`src/codeplag/cluster/graph.py`, `src/codeplag/report/{schema,html,templates/*}`

## Acceptance criteria
- A synthetic cohort with a planted 4-student group is recovered as one cluster.
- HTML report opens offline and highlights correct line ranges.

## Implementation notes
* `cluster.graph.find_clusters(pairs, threshold, timestamps, seed=0)`: weighted graph of pairs at or above
  the flagging threshold, `networkx` Louvain (fixed seed), communities of size ≥ 2. Each `Cluster` has
  members, internal edges, mean probability, density and a **likely source**: the earliest timestamp if
  every member has one; otherwise the member whose code the others contain most (mean containment of
  the others in it); `None` when the top two differ by < 0.05 (no guess is better than a wrong one).
* `report.schema` (pydantic) is the single JSON format for CLI, API and dashboard: `Report` with
  submissions, ranked `PairReport`s (probability, flagged, features, cohort percentiles, SHAP, top drivers,
  `Region`s), `ClusterReport`s, archive matches, threshold, model, timings, disclaimer.
* Regions: GST tiles and maximal AST subtree matches as line spans in the **original** files (token →
  line maps from Stage 01), and for semantic evidence the top function pairs (`ChunkMatch`). Archive
  matches carry no regions (only fingerprints are archived).
* `report.html.write_html`: Jinja2, `index.html` (summary, histogram, groups, ranked table) and
  `pairs/N.html` (side-by-side code, one colour per region, SHAP bars, percentiles). CSS is inlined; no
  scripts, fonts or CDNs, so it opens offline from a ZIP.
* The pair page says "SHAP, log-odds" when the trained model is used, and "weighted contributions to
  the average" with the heuristic fallback, so uncalibrated scores are never presented as probabilities.

## Results
* `tests/cluster/test_cluster_and_report.py`: planted group of 4 recovered as one cluster (and nothing
  else clustered), source = earliest submitter; highlighted line ranges match the copied functions; the
  disclaimer is on every page; no `http(s)://` references in the output.
* Checked visually in a browser (CLI report on 33 submissions with a planted group): highlights line up
  with the copied code in both panes.
