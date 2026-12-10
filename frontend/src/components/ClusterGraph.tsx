import { useMemo } from "react";
import { forceCenter, forceLink, forceManyBody, forceSimulation, type SimulationNodeDatum } from "d3-force";
import type { Cluster, Pair } from "../api";

interface Node extends SimulationNodeDatum { id: string; group: number }
const COLOURS = ["#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c", "#0891b2", "#be185d", "#65a30d"];

// Flagged pairs as a graph: edge thickness = probability, colour = Louvain group.
export function ClusterGraph({ pairs, clusters, onSelect }: { pairs: Pair[]; clusters: Cluster[]; onSelect: (p: Pair) => void }) {
  const W = 640, H = 380;
  const { nodes, links } = useMemo(() => {
    const groupOf = new Map<string, number>();
    clusters.forEach((c, i) => c.members.forEach((m) => groupOf.set(m, i)));
    const ids = new Set(pairs.flatMap((p) => [p.a, p.b]));
    const nodes: Node[] = [...ids].map((id) => ({ id, group: groupOf.get(id) ?? -1 }));
    const links = pairs.map((p) => ({ source: p.a, target: p.b, pair: p }));
    const sim = forceSimulation(nodes)
      .force("link", forceLink<Node, { source: string | Node; target: string | Node }>(links).id((d) => d.id).distance(70))
      .force("charge", forceManyBody().strength(-160))
      .force("center", forceCenter(W / 2, H / 2))
      .stop();
    for (let i = 0; i < 300; i++) sim.tick();
    nodes.forEach((n) => { n.x = Math.max(20, Math.min(W - 20, n.x ?? 0)); n.y = Math.max(20, Math.min(H - 20, n.y ?? 0)); });
    return { nodes, links: links as unknown as { source: Node; target: Node; pair: Pair }[] };
  }, [pairs, clusters]);
  if (!nodes.length) return <p className="muted">No flagged pairs.</p>;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="graph" role="img" aria-label="Collusion graph">
      {links.map((l, i) => (
        <line key={i} x1={l.source.x} y1={l.source.y} x2={l.target.x} y2={l.target.y}
          strokeWidth={1 + 6 * l.pair.probability} className="edge" onClick={() => onSelect(l.pair)}>
          <title>{`${l.pair.a} ↔ ${l.pair.b}: ${l.pair.probability.toFixed(3)}`}</title>
        </line>
      ))}
      {nodes.map((n) => (
        <g key={n.id} transform={`translate(${n.x},${n.y})`}>
          <circle r={9} fill={n.group >= 0 ? COLOURS[n.group % COLOURS.length] : "#94a3b8"} />
          <text y={-13} textAnchor="middle" className="small">{n.id}</text>
        </g>
      ))}
    </svg>
  );
}
