import { useState } from "react";
import { cn } from "@/shared/lib/cn";
import { axisText, linear, niceTicks, useElementWidth } from "./utils";

export interface ScatterPoint {
  id: string;
  x: number;
  y: number;
  label: string;
  /** Flagged points use a diamond mark in the critical colour (shape + colour, never colour alone). */
  flagged?: boolean;
}

interface Props {
  points: ScatterPoint[];
  ariaLabel: string;
  xLabel: string;
  yLabel: string;
  height?: number;
  threshold?: { value: number; label: string };
  onSelect?: (id: string) => void;
  selectedId?: string | null;
  className?: string;
}

const M = { top: 12, right: 14, bottom: 40, left: 46 };

export function ScatterChart({ points, ariaLabel, xLabel, yLabel, height = 300, threshold, onSelect, selectedId, className }: Props) {
  const [ref, width] = useElementWidth<HTMLDivElement>();
  const [hover, setHover] = useState<string | null>(null);
  const xMax = Math.max(...points.map((p) => p.x), 1);
  const yMax = Math.max(...points.map((p) => p.y), threshold?.value ?? 0, 1);
  const xt = niceTicks(0, xMax, 5, true);
  const yt = niceTicks(0, yMax, 5, true);
  const sx = linear(0, xt[xt.length - 1] ?? xMax, M.left, width - M.right);
  const sy = linear(0, yt[yt.length - 1] ?? yMax, height - M.bottom, M.top);
  const hovered = points.find((p) => p.id === hover);

  return (
    <div ref={ref} className={cn("relative", className)}>
      <svg width={width} height={height} role="img" aria-label={ariaLabel} className="block overflow-visible">
        {yt.map((t) => (
          <g key={`y${t}`}>
            <line x1={M.left} x2={width - M.right} y1={sy(t)} y2={sy(t)} stroke="var(--grid)" />
            <text x={M.left - 8} y={sy(t)} dy="0.32em" textAnchor="end" style={axisText} className="tnum">
              {t}
            </text>
          </g>
        ))}
        {xt.map((t) => (
          <text key={`x${t}`} x={sx(t)} y={height - M.bottom + 16} textAnchor="middle" style={axisText} className="tnum">
            {t}
          </text>
        ))}
        <line x1={M.left} x2={width - M.right} y1={height - M.bottom} y2={height - M.bottom} stroke="var(--axis)" />
        <text x={(M.left + width - M.right) / 2} y={height - 4} textAnchor="middle" style={axisText}>
          {xLabel}
        </text>
        <text transform={`translate(12 ${(M.top + height - M.bottom) / 2}) rotate(-90)`} textAnchor="middle" style={axisText}>
          {yLabel}
        </text>
        {threshold ? (
          <g>
            <line x1={M.left} x2={width - M.right} y1={sy(threshold.value)} y2={sy(threshold.value)} stroke="var(--muted)" strokeDasharray="4 4" />
            <text x={width - M.right - 2} y={sy(threshold.value) - 5} textAnchor="end" style={axisText}>
              {threshold.label}
            </text>
          </g>
        ) : null}
        {points.map((p) => {
          const cx = sx(p.x);
          const cy = sy(p.y);
          const on = p.id === hover || p.id === selectedId;
          const r = on ? 6 : 4.5;
          return (
            <g key={p.id} onPointerEnter={() => setHover(p.id)} onPointerLeave={() => setHover(null)} onClick={() => onSelect?.(p.id)} style={{ cursor: onSelect ? "pointer" : "default" }}>
              <circle cx={cx} cy={cy} r={12} fill="transparent" />
              {p.flagged ? (
                <rect x={cx - r} y={cy - r} width={r * 2} height={r * 2} transform={`rotate(45 ${cx} ${cy})`} fill="var(--critical)" stroke="var(--surface)" strokeWidth={1.5} opacity={0.95} />
              ) : (
                <circle cx={cx} cy={cy} r={r} fill="var(--s1)" stroke="var(--surface)" strokeWidth={1.5} opacity={0.85} />
              )}
            </g>
          );
        })}
      </svg>
      {hovered ? (
        <div className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-full rounded-md border border-line bg-raised px-2.5 py-1.5 text-xs whitespace-nowrap" style={{ left: Math.min(Math.max(sx(hovered.x), 100), width - 100), top: sy(hovered.y) - 10, boxShadow: "var(--shadow-pop)" }}>
          <p className="font-mono text-fg">{hovered.label}</p>
          <p className="text-muted">
            {xLabel}: <span className="tnum text-fg">{hovered.x}</span> · {yLabel}: <span className="tnum text-fg">{hovered.y}</span>
          </p>
        </div>
      ) : null}
    </div>
  );
}
