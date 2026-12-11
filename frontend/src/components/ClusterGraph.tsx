import { useMemo } from "react";
import { forceCenter, forceLink, forceManyBody, forceSimulation, type SimulationNodeDatum } from "d3-force";
import type { Cluster, Pair } from "@/api";

interface Node extends SimulationNodeDatum { id: string; group: number }
const GROUP_COLOURS = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)", "var(--chart-4)", "var(--chart-5)"];

// Flagged pairs as a graph: edge thickness = probability, colour = Louvain group. Click an edge to open it.
export function ClusterGraph({ pairs, clusters, onSelect }: { pairs: Pair[]; clusters: Cluster[]; onSelect: (p: Pair) => void }) {
  const W = 640, H = 340;
  const { nodes, links } = useMemo(() => {
    const groupOf = new Map<string, number>();
    clusters.forEach((c, i) => c.members.forEach((m) => groupOf.set(m, i)));
    const ids = new Set(pairs.flatMap((p) => [p.a, p.b]));
    const nodes: Node[] = [...ids].map((id) => ({ id, group: groupOf.get(id) ?? -1 }));
    const links = pairs.map((p) => ({ source: p.a, target: p.b, pair: p }));
    const sim = forceSimulation(nodes)
      .force("link", forceLink<Node, { source: string | Node; target: string | Node }>(links).id((d) => d.id).distance(80))
      .force("charge", forceManyBody().strength(-180))
      .force("center", forceCenter(W / 2, H / 2))
      .stop();
    for (let i = 0; i < 300; i++) sim.tick();
    nodes.forEach((n) => { n.x = Math.max(40, Math.min(W - 40, n.x ?? 0)); n.y = Math.max(24, Math.min(H - 16, n.y ?? 0)); });
    return { nodes, links: links as unknown as { source: Node; target: Node; pair: Pair }[] };
  }, [pairs, clusters]);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img" aria-label="Graph of flagged pairs and groups">
      {links.map((l, i) => (
        <line key={i} x1={l.source.x} y1={l.source.y} x2={l.target.x} y2={l.target.y}
          strokeWidth={1 + 6 * l.pair.probability} strokeLinecap="round"
          className="cursor-pointer stroke-muted-foreground/40 transition-colors hover:stroke-primary"
          onClick={() => onSelect(l.pair)}>
          <title>{`${l.pair.a} ↔ ${l.pair.b}: ${l.pair.probability.toFixed(3)}`}</title>
        </line>
      ))}
      {nodes.map((n) => (
        <g key={n.id} transform={`translate(${n.x},${n.y})`}>
          <circle r={9} fill={n.group >= 0 ? GROUP_COLOURS[n.group % GROUP_COLOURS.length] : "var(--muted-foreground)"}
            className="stroke-background" strokeWidth={2} />
          <text y={-14} textAnchor="middle" className="fill-foreground text-[11px]">{n.id}</text>
        </g>
      ))}
    </svg>
  );
}
