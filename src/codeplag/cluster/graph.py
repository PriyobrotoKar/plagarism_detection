"""Collusion groups (report §Cohort-Level Collusion Detection).

Vertices are submissions; an edge joins a pair whose calibrated probability is at least the reporting
threshold, weighted by that probability. Louvain communities of size >= 2 are reported as groups.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import networkx as nx

from codeplag.types import PairScore


@dataclass
class Cluster:
    id: int
    members: list[str]
    edges: list[tuple[str, str, float]]
    mean_probability: float
    density: float
    source: str | None = None
    source_reason: str = ""
    meta: dict = field(default_factory=dict)


def build_graph(pairs: list[PairScore], threshold: float) -> nx.Graph:
    g = nx.Graph()
    for p in pairs:
        prob = p.probability if p.probability is not None else 0.0
        if prob >= threshold:
            g.add_edge(p.a, p.b, weight=float(prob))
    return g


def likely_source(members: list[str], pairs: dict[tuple[str, str], PairScore],
                  timestamps: dict[str, float | None] | None = None) -> tuple[str | None, str]:
    """Earliest submission if every member has a timestamp; otherwise the member whose own content is
    most contained in the others (mean containment C(x -> y) over the group)."""
    if timestamps and all(timestamps.get(m) is not None for m in members):
        first = min(members, key=lambda m: timestamps[m] or 0.0)
        return first, "earliest submission time"
    score = {}
    for x in members:
        vals = []
        for y in members:
            if x == y:
                continue
            if (x, y) in pairs:
                vals.append(pairs[(x, y)].features.get("lex_containment_ab", 0.0))
            elif (y, x) in pairs:
                vals.append(pairs[(y, x)].features.get("lex_containment_ba", 0.0))
        if vals:
            score[x] = sum(vals) / len(vals)
    if not score:
        return None, ""
    ranked = sorted(score.items(), key=lambda kv: -kv[1])
    if len(ranked) > 1 and ranked[0][1] - ranked[1][1] < 0.05:
        return None, "no clear source (members contain each other about equally)"
    return ranked[0][0], f"its code is most contained in the others' (mean containment {ranked[0][1]:.2f})"


def find_clusters(pairs: list[PairScore], threshold: float, timestamps: dict[str, float | None] | None = None,
                  seed: int = 0, resolution: float = 1.0) -> list[Cluster]:
    g = build_graph(pairs, threshold)
    if g.number_of_edges() == 0:
        return []
    communities = nx.community.louvain_communities(g, weight="weight", resolution=resolution, seed=seed)
    by_key = {(p.a, p.b): p for p in pairs}
    clusters: list[Cluster] = []
    for members in sorted((sorted(c) for c in communities if len(c) >= 2), key=lambda c: (-len(c), c)):
        sub = g.subgraph(members)
        edges = sorted(((a, b, d["weight"]) for a, b, d in sub.edges(data=True)), key=lambda e: -e[2])
        source, reason = likely_source(members, by_key, timestamps)
        clusters.append(Cluster(len(clusters) + 1, members, edges,
                                sum(w for *_, w in edges) / len(edges) if edges else 0.0,
                                nx.density(sub), source, reason))
    return clusters
