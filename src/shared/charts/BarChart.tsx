import { useState } from "react";
import { cn } from "@/shared/lib/cn";
import { axisText, linear, niceTicks, useElementWidth } from "./utils";

export interface BarDatum {
  label: string;
  value: number;
  color?: string;
  /** Extra line shown in the tooltip. */
  detail?: string;
}

interface BarChartProps {
  data: BarDatum[];
  ariaLabel: string;
  height?: number;
  formatValue?: (v: number) => string;
  className?: string;
}

const M = { top: 18, right: 8, bottom: 26, left: 40 };

/** Vertical bars: thin, rounded at the data end, anchored to the baseline, 2px gaps. */
export function BarChart({ data, ariaLabel, height = 200, formatValue = (v) => String(v), className }: BarChartProps) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [active, setActive] = useState<number | null>(null);
  const max = Math.max(...data.map((d) => d.value), 1);
  const ticks = niceTicks(0, max, 4, true);
  const top = ticks[ticks.length - 1] ?? max;
  const sy = linear(0, top, height - M.bottom, M.top);
  const plotW = width - M.left - M.right;
  const slot = plotW / Math.max(data.length, 1);
  const barW = Math.min(44, Math.max(8, slot - 8));
  const showValues = data.length <= 8;

  return (
    <div ref={ref} className={cn("relative", className)}>
      <svg width={width} height={height} role="img" aria-label={ariaLabel} className="block overflow-visible">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={M.left} x2={width - M.right} y1={sy(t)} y2={sy(t)} stroke="var(--grid)" />
            <text x={M.left - 8} y={sy(t)} dy="0.32em" textAnchor="end" style={axisText} className="tnum">
              {formatValue(t)}
            </text>
          </g>
        ))}
        <line x1={M.left} x2={width - M.right} y1={height - M.bottom} y2={height - M.bottom} stroke="var(--axis)" />
        {data.map((d, i) => {
          const cx = M.left + slot * i + slot / 2;
          const h = Math.max(0, height - M.bottom - sy(d.value));
          const x = cx - barW / 2;
          const y = height - M.bottom - h;
          const r = Math.min(4, h, barW / 2);
          const path = h === 0 ? "" : `M${x},${height - M.bottom} V${y + r} Q${x},${y} ${x + r},${y} H${x + barW - r} Q${x + barW},${y} ${x + barW},${y + r} V${height - M.bottom} Z`;
          return (
            <g key={d.label} opacity={active === null || active === i ? 1 : 0.55}>
              <path d={path} fill={d.color ?? "var(--s1)"} />
              {showValues && h > 0 ? (
                <text x={cx} y={y - 5} textAnchor="middle" style={axisText} className="tnum">
                  {formatValue(d.value)}
                </text>
              ) : null}
              <text x={cx} y={height - 8} textAnchor="middle" style={axisText}>
                {d.label}
              </text>
              <rect x={cx - slot / 2} y={M.top} width={slot} height={height - M.top - M.bottom} fill="transparent" onPointerEnter={() => setActive(i)} onPointerLeave={() => setActive(null)} />
            </g>
          );
        })}
      </svg>
      {active !== null && data[active] ? (
        <div className="pointer-events-none absolute top-0 z-10 -translate-x-1/2 rounded-md border border-line bg-raised px-2.5 py-1.5 text-xs whitespace-nowrap" style={{ left: Math.min(Math.max(M.left + slot * active + slot / 2, 60), width - 60), boxShadow: "var(--shadow-pop)" }}>
          <p className="font-medium text-fg">{data[active].label}</p>
          <p className="text-muted">
            <span className="tnum font-medium text-fg">{formatValue(data[active].value)}</span> {data[active].detail ?? ""}
          </p>
        </div>
      ) : null}
      <div className="sr-only"><table>
        <caption>{ariaLabel}</caption>
        <tbody>
          {data.map((d) => (
            <tr key={d.label}>
              <th scope="row">{d.label}</th>
              <td>{formatValue(d.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </div>
  );
}
