export function Histogram({ bins, threshold }: { bins: { lo: number; hi: number; count: number }[]; threshold: number | null }) {
  const peak = Math.max(1, ...bins.map((b) => b.count));
  const w = 520, h = 140, bw = w / bins.length;
  return (
    <svg viewBox={`0 0 ${w} ${h + 18}`} className="hist" role="img" aria-label="Probability histogram">
      {bins.map((b, i) => {
        const bh = (b.count / peak) * (h - 14);
        const hot = threshold !== null && b.hi > threshold;
        return (
          <g key={i}>
            <rect x={i * bw + 1} y={h - bh} width={bw - 2} height={bh} className={hot ? "bar hot" : "bar"}>
              <title>{`${b.lo.toFixed(2)}–${b.hi.toFixed(2)}: ${b.count} pairs`}</title>
            </rect>
            {b.count > 0 && <text x={i * bw + bw / 2} y={h - bh - 3} textAnchor="middle" className="small">{b.count}</text>}
          </g>
        );
      })}
      {threshold !== null && <line x1={threshold * w} x2={threshold * w} y1={0} y2={h} className="threshold" />}
      {[0, 0.25, 0.5, 0.75, 1].map((t) => (
        <text key={t} x={Math.min(w - 10, Math.max(10, t * w))} y={h + 14} textAnchor="middle" className="small">{t}</text>
      ))}
    </svg>
  );
}
