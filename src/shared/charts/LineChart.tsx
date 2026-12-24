import { useMemo, useState, type KeyboardEvent, type PointerEvent } from "react";
import { cn } from "@/shared/lib/cn";
import { axisText, linear, niceTicks, useElementWidth } from "./utils";

export interface LineSeries {
  id: string;
  label: string;
  color: string;
  points: Array<{ x: number; y: number }>;
}

interface LineChartProps {
  series: LineSeries[];
  ariaLabel: string;
  height?: number;
  yMin?: number;
  yMax?: number;
  formatY?: (v: number) => string;
  formatX?: (v: number) => string;
  threshold?: { value: number; label: string };
  /** Clamp the automatically fitted y-range (e.g. [0, 100] for scores). */
  bounds?: [number, number];
  area?: boolean;
  className?: string;
}

const M = { top: 12, right: 14, bottom: 26, left: 38 };
const dateFmt = (v: number) => new Date(v).toLocaleDateString("en", { month: "short", day: "numeric" });

/** Line/area chart with crosshair tooltip, keyboard stepping and a screen-reader data table. */
export function LineChart({ series, ariaLabel, height = 220, yMin, yMax, formatY = (v) => String(Math.round(v * 10) / 10), formatX = dateFmt, threshold, area, bounds, className }: LineChartProps) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);

  const xs = useMemo(() => Array.from(new Set(series.flatMap((s) => s.points.map((p) => p.x)))).sort((a, b) => a - b), [series]);
  const allY = series.flatMap((s) => s.points.map((p) => p.y));
  const lo = yMin ?? Math.min(...allY, threshold?.value ?? Infinity);
  const hi = yMax ?? Math.max(...allY, threshold?.value ?? -Infinity);
  const pad = yMin !== undefined && yMax !== undefined ? 0 : Math.max((hi - lo) * 0.12, 1);
  const y0 = yMin ?? Math.max(bounds?.[0] ?? -Infinity, Math.floor(lo - pad));
  const y1 = yMax ?? Math.min(bounds?.[1] ?? Infinity, Math.ceil(hi + pad));
  const xMin = xs[0] ?? 0;
  const xMax = xs.length > 1 ? (xs[xs.length - 1] as number) : xMin + 86_400_000;
  const sx = linear(xMin, xMax, M.left, width - M.right);
  const sy = linear(y0, y1, height - M.bottom, M.top);
  const yTicks = niceTicks(y0, y1, 4);
  const xTickIdx = xs.length <= 5 ? xs.map((_, i) => i) : [0, 1, 2, 3, 4].map((i) => Math.round((i * (xs.length - 1)) / 4));

  const nearest = (clientX: number, rect: DOMRect): number => {
    const px = clientX - rect.left;
    let best = 0;
    let bestDist = Infinity;
    xs.forEach((x, i) => {
      const d = Math.abs(sx(x) - px);
      if (d < bestDist) {
        bestDist = d;
        best = i;
      }
    });
    return best;
  };
  const onMove = (e: PointerEvent<SVGRectElement>) => setHover(nearest(e.clientX, e.currentTarget.getBoundingClientRect()));
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "ArrowRight") setHover((h) => Math.min(xs.length - 1, (h ?? -1) + 1));
    else if (e.key === "ArrowLeft") setHover((h) => Math.max(0, (h ?? xs.length) - 1));
    else if (e.key === "Escape") setHover(null);
    else return;
    e.preventDefault();
  };

  const hx = hover !== null ? xs[hover] : undefined;
  const tipLeft = hx !== undefined ? Math.min(Math.max(sx(hx), 90), width - 90) : 0;

  return (
    <div className={cn("relative", className)}>
      {series.length > 1 ? (
        <ul className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
          {series.map((s) => (
            <li key={s.id} className="inline-flex items-center gap-1.5">
              <span aria-hidden className="h-0.5 w-3 rounded" style={{ background: s.color }} />
              {s.label}
            </li>
          ))}
        </ul>
      ) : null}
      <div ref={ref} tabIndex={0} onKeyDown={onKey} onBlur={() => setHover(null)} aria-label={`${ariaLabel}. Use left and right arrow keys to inspect values.`} role="group" className="relative rounded-md">
        <svg width={width} height={height} role="img" aria-label={ariaLabel} className="block overflow-visible">
          {yTicks.map((t) => (
            <g key={t}>
              <line x1={M.left} x2={width - M.right} y1={sy(t)} y2={sy(t)} stroke="var(--grid)" strokeWidth={1} />
              <text x={M.left - 8} y={sy(t)} dy="0.32em" textAnchor="end" style={axisText} className="tnum">
                {formatY(t)}
              </text>
            </g>
          ))}
          <line x1={M.left} x2={width - M.right} y1={height - M.bottom} y2={height - M.bottom} stroke="var(--axis)" />
          {xTickIdx.map((i, k) => {
            const x = xs[i];
            if (x === undefined) return null;
            const anchor = k === 0 && xTickIdx.length > 1 ? "start" : k === xTickIdx.length - 1 && xTickIdx.length > 1 ? "end" : "middle";
            return (
              <text key={i} x={sx(x)} y={height - 8} textAnchor={anchor} style={axisText}>
                {formatX(x)}
              </text>
            );
          })}
          {threshold ? (
            <g>
              <line x1={M.left} x2={width - M.right} y1={sy(threshold.value)} y2={sy(threshold.value)} stroke="var(--muted)" strokeDasharray="4 4" />
              <text x={width - M.right} y={sy(threshold.value) - 5} textAnchor="end" style={axisText}>
                {threshold.label}
              </text>
            </g>
          ) : null}
          {series.map((s) => {
            const d = s.points.map((p, i) => `${i === 0 ? "M" : "L"}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join(" ");
            const first = s.points[0];
            const last = s.points[s.points.length - 1];
            return (
              <g key={s.id}>
                {area && first && last ? <path d={`${d} L${sx(last.x)},${sy(y0)} L${sx(first.x)},${sy(y0)} Z`} fill={s.color} opacity={0.1} /> : null}
                <path d={d} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
                {s.points.length <= 14 ? s.points.map((p) => <circle key={p.x} cx={sx(p.x)} cy={sy(p.y)} r={2.5} fill={s.color} stroke="var(--surface)" strokeWidth={1.5} />) : null}
              </g>
            );
          })}
          {hx !== undefined ? (
            <g>
              <line x1={sx(hx)} x2={sx(hx)} y1={M.top} y2={height - M.bottom} stroke="var(--line-strong)" />
              {series.map((s) => {
                const p = s.points.find((q) => q.x === hx);
                return p ? <circle key={s.id} cx={sx(p.x)} cy={sy(p.y)} r={4.5} fill={s.color} stroke="var(--surface)" strokeWidth={2} /> : null;
              })}
            </g>
          ) : null}
          <rect x={M.left} y={M.top} width={Math.max(0, width - M.left - M.right)} height={height - M.top - M.bottom} fill="transparent" onPointerMove={onMove} onPointerLeave={() => setHover(null)} />
        </svg>
        {hx !== undefined ? (
          <div className="pointer-events-none absolute top-0 z-10 -translate-x-1/2 rounded-md border border-line bg-raised px-2.5 py-1.5 text-xs" style={{ left: tipLeft, boxShadow: "var(--shadow-pop)" }}>
            <p className="font-medium text-fg">{formatX(hx)}</p>
            {series.map((s) => {
              const p = s.points.find((q) => q.x === hx);
              return p ? (
                <p key={s.id} className="mt-0.5 flex items-center gap-1.5 whitespace-nowrap text-muted">
                  <span aria-hidden className="size-2 rounded-full" style={{ background: s.color }} />
                  {series.length > 1 ? `${s.label}: ` : ""}
                  <span className="tnum font-medium text-fg">{formatY(p.y)}</span>
                </p>
              ) : null;
            })}
          </div>
        ) : null}
      </div>
      <div className="sr-only"><table>
        <caption>{ariaLabel}</caption>
        <thead>
          <tr>
            <th scope="col">Date</th>
            {series.map((s) => (
              <th key={s.id} scope="col">
                {s.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {xs.map((x) => (
            <tr key={x}>
              <th scope="row">{formatX(x)}</th>
              {series.map((s) => (
                <td key={s.id}>{formatY(s.points.find((p) => p.x === x)?.y ?? NaN)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}
