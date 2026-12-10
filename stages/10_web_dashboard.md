# Stage 10 — Web Dashboard (`frontend/`)

## Goal
Instructor-facing UI described in report §"User Interface and Workflow". Objective **O8** (dashboard part).

## Dependencies
Stage 09. Stack: React + TypeScript (Vite), Monaco editor for side-by-side code, a graph library
(e.g. Cytoscape.js / react-force-graph), a chart library for histograms/SHAP bars.

## Tasks
- [ ] **New analysis** screen: ZIP upload (flat or folder-per-student), language select, optional template, archive toggle.
- [ ] **Overview**: probability histogram, #flagged pairs/clusters, sortable ranked pair table.
- [ ] **Cluster view**: interactive graph, edge thickness = probability, groups highlighted.
- [ ] **Pair report**: Monaco side-by-side diff with matching colour highlights, per-signal scores &
  percentiles, SHAP bars, function-pair list, **Confirm / Dismiss** buttons.
- [ ] Persistent disclaimer: results are evidence, not verdicts.
- [ ] Deletion of analyses.

## Files produced
`frontend/src/**`

## Acceptance criteria
- Full flow usable in browser against the local backend; screenshots captured for the final report.
