import { cn } from "@/shared/lib/cn";

export function Sparkline({ values, label, width = 72, height = 24, className }: { values: number[]; label: string; width?: number; height?: number; className?: string }) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const pts = values.map((v, i) => [(i / (values.length - 1)) * (width - 4) + 2, height - 3 - ((v - min) / span) * (height - 6)] as const);
  const d = pts.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const last = pts[pts.length - 1];
  return (
    <svg role="img" aria-label={`${label}: from ${values[0]} to ${values[values.length - 1]}`} width={width} height={height} viewBox={`0 0 ${width} ${height}`} className={cn("shrink-0", className)}>
      <path d={d} fill="none" stroke="var(--s1)" strokeWidth={1.75} strokeLinejoin="round" strokeLinecap="round" />
      {last ? <circle cx={last[0]} cy={last[1]} r={2.5} fill="var(--s1)" stroke="var(--surface)" strokeWidth={1.5} /> : null}
    </svg>
  );
}
