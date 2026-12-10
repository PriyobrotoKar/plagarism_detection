# Stage 10 — Web Dashboard (`frontend/`)

## Goal
Instructor-facing UI described in report §"User Interface and Workflow". Objective **O8** (dashboard part).

## Dependencies
Stage 09. Stack: React + TypeScript (Vite), Monaco editor for side-by-side code, a graph library
(e.g. Cytoscape.js / react-force-graph), a chart library for histograms/SHAP bars.

## Tasks
- [x] **New analysis** screen: ZIP upload (flat or folder-per-student), language select, optional template, archive toggle.
- [x] **Overview**: probability histogram, #flagged pairs/clusters, sortable ranked pair table.
- [x] **Cluster view**: interactive graph, edge thickness = probability, groups highlighted.
- [x] **Pair report**: Monaco side-by-side diff with matching colour highlights, per-signal scores &
  percentiles, SHAP bars, function-pair list, **Confirm / Dismiss** buttons.
- [x] Persistent disclaimer: results are evidence, not verdicts.
- [x] Deletion of analyses.

## Files produced
`frontend/src/**`

## Acceptance criteria
- Full flow usable in browser against the local backend; screenshots captured for the final report.

## Implementation notes
* React 19 + TypeScript + Vite (`frontend/`), React Router. `npm run dev` proxies `/api` to the API on
  :8000; in Docker, nginx serves the build and proxies `/api` (`frontend/nginx.conf`).
* Pages: **Analyses** (new-analysis form with ZIP, optional template, language, name, semantic toggle,
  course/assignment picker and archive toggle; list with status and delete), **Overview** (polls
  progress; summary cards; probability histogram with the threshold; collusion graph; ranked, sortable
  pair table with decisions; link to the static HTML report), **Pair** (calibrated probability, per-signal
  scores with cohort percentiles, SHAP bars, Confirm/Dismiss with note and history, matching-region
  legend that scrolls both panes, Monaco side-by-side code with one colour per region).
* Graph: `d3-force` layout drawn as SVG (lighter than Cytoscape for groups of tens of nodes); edge
  width = probability, node colour = Louvain group; clicking an edge opens the pair. Histogram and SHAP
  bars are plain SVG/CSS (no chart library).
* Monaco is bundled locally (no CDN) so the dashboard works on an isolated network.
* The disclaimer banner is on every page; with the heuristic fallback the UI says "similarity score"
  instead of "probability".

## Results
* Built (`npm run build`, type-checked) and exercised in a browser against the local API: upload →
  progress → overview (23 submissions, 6 flagged pairs, the planted group of 4 shown as one cluster) →
  pair page with highlighted regions → Confirm recorded and shown; course/assignment creation.
* Screenshots for the report (`docs/screenshots/`): `overview.jpg` (23-student C cohort with a planted
  group of 4), `pair_evidence.jpg` (a disguised copy: exact token runs painted, encoder-matched functions
  as gutter bars, SHAP drivers), `pair_dismissed.jpg` (an independent same-algorithm pair, dismissed with
  a note). 1400×1000 viewport, saved at 800×571; retake at full resolution for print if needed.
* Fixes from that review: probabilities ≥ 0.9995 show as ">0.999"; function-level semantic matches are
  drawn as gutter bars (a whole-file `<module>` match had painted over the exact matches); context
  features are not listed as "drivers".
