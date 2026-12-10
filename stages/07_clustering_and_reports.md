# Stage 07 — Collusion Clustering & Explainable Reports (`codeplag.cluster`, `codeplag.report`)

## Goal
Move from isolated pairs to collusion groups, and give instructors verifiable evidence for every alert.
Implements report §"Cohort-Level Collusion Detection", §"Explainability" and objectives **O6**, **O7**.

## Dependencies
Stage 06 (probabilities, SHAP), Stage 04 (tiles), Stage 05 (function matches). Library: `networkx`.

## Tasks
### Clustering
- [ ] Build weighted graph: vertices = submissions, edge if calibrated `p_ab` > reporting threshold.
- [ ] Louvain community detection (`networkx.community.louvain_communities`).
- [ ] Per-group: members, internal edge weights, likely **source** (highest containment in others, or earliest timestamp).
- [ ] Archive matches reported separately.

### Reports
- [ ] JSON report schema (pairs, scores, percentiles, SHAP, matches, clusters) — single source for CLI, API and UI.
- [ ] Static HTML report (Jinja2): side-by-side **original** code with GST tiles / AST matches highlighted in matching colours.
- [ ] Per-signal scores + cohort percentiles; SHAP bar chart.
- [ ] For semantic-only matches: top function pairs by chunk similarity.
- [ ] Disclaimer on every report: high score ≠ proof; requires human review (report §Ethics).

## Files produced
`src/codeplag/cluster/graph.py`, `src/codeplag/report/{schema,html,templates/*}`

## Acceptance criteria
- A synthetic cohort with a planted 4-student group is recovered as one cluster.
- HTML report opens offline and highlights correct line ranges.
