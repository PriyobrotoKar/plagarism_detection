import { Bar, BarChart, CartesianGrid, Cell, XAxis, YAxis } from "recharts";
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart";

const config = {
  count: { label: "Pairs", color: "var(--chart-1)" },
  flagged: { label: "Flagged", color: "var(--chart-2)" },
} satisfies ChartConfig;

// Distribution of candidate-pair probabilities; bins above the flagging threshold are highlighted.
export function Histogram({ bins, threshold }: { bins: { lo: number; hi: number; count: number }[]; threshold: number | null }) {
  const data = bins.map((b) => ({
    range: `${b.lo.toFixed(2)}–${b.hi.toFixed(2)}`, start: b.lo.toFixed(2), count: b.count,
    hot: threshold !== null && b.hi > threshold,
  }));
  return (
    <ChartContainer config={config} className="aspect-auto h-56 w-full">
      <BarChart data={data} margin={{ top: 16, left: -16, right: 4 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="start" tickLine={false} axisLine={false} interval={3} fontSize={11} />
        <YAxis tickLine={false} axisLine={false} allowDecimals={false} scale="sqrt" fontSize={11} />
        <ChartTooltip cursor={false} content={<ChartTooltipContent labelFormatter={(_, p) => `p ${p?.[0]?.payload?.range ?? ""}`} />} />
        <Bar dataKey="count" radius={4} isAnimationActive={false} label={{ position: "top", fontSize: 11, className: "fill-muted-foreground" }}>
          {data.map((d) => <Cell key={d.range} fill={d.hot ? "var(--color-flagged)" : "var(--color-count)"} />)}
        </Bar>
      </BarChart>
    </ChartContainer>
  );
}
