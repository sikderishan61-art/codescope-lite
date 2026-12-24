import { useMemo, useState } from "react";
import { forceLayout } from "@/shared/lib/graph";
import { SERIES } from "./utils";

export interface GraphNode {
  id: string;
  label: string;
  size: number;
  /** Index into the categorical palette (e.g. layer order). */
  group: number;
  groupLabel: string;
}
export interface GraphLink {
  source: string;
  target: string;
  weight: number;
  /** Part of a dependency cycle. */
  cyclic: boolean;
}

const W = 900;
const H = 540;

interface Props {
  nodes: GraphNode[];
  links: GraphLink[];
  selectedId: string | null;
  onSelect: (id: string | null) => void;
  ariaLabel: string;
}

/** Directed dependency graph. Cycle edges are red and dashed; selecting a node highlights its edges. */
export function GraphView({ nodes, links, selectedId, onSelect, ariaLabel }: Props) {
  const [hover, setHover] = useState<string | null>(null);
  const positions = useMemo(() => {
    const placed = forceLayout(
      nodes.map((n) => n.id),
      links,
      W,
      H,
    );
    return new Map(placed.map((p) => [p.id, p] as const));
  }, [nodes, links]);

  const maxSize = Math.max(...nodes.map((n) => n.size), 1);
  const radius = (n: GraphNode) => 10 + Math.sqrt(n.size / maxSize) * 16;
  const byId = new Map(nodes.map((n) => [n.id, n] as const));
  const focus = hover ?? selectedId;
  const touches = (l: GraphLink) => focus !== null && (l.source === focus || l.target === focus);
  const neighbours = new Set<string>(focus ? [focus] : []);
  if (focus) for (const l of links) if (touches(l)) (neighbours.add(l.source), neighbours.add(l.target));

  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="group" aria-label={ariaLabel} className="block h-auto w-full min-w-[640px]" onClick={() => onSelect(null)}>
      {links.map((l) => {
        const a = positions.get(l.source);
        const b = positions.get(l.target);
        const na = byId.get(l.source);
        const nb = byId.get(l.target);
        if (!a || !b || !na || !nb) return null;
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const dist = Math.hypot(dx, dy) || 1;
        const ux = dx / dist;
        const uy = dy / dist;
        const bend = Math.min(36, dist * 0.14);
        const cx = (a.x + b.x) / 2 - uy * bend;
        const cy = (a.y + b.y) / 2 + ux * bend;
        // Start/end on node borders along the curve's tangents.
        const t0x = cx - a.x, t0y = cy - a.y, t0 = Math.hypot(t0x, t0y) || 1;
        const t1x = b.x - cx, t1y = b.y - cy, t1 = Math.hypot(t1x, t1y) || 1;
        const sxp = a.x + (t0x / t0) * (radius(na) + 2);
        const syp = a.y + (t0y / t0) * (radius(na) + 2);
        const exp = b.x - (t1x / t1) * (radius(nb) + 3);
        const eyp = b.y - (t1y / t1) * (radius(nb) + 3);
        const hx = t1x / t1, hy = t1y / t1;
        const arrow = `${exp},${eyp} ${exp - hx * 8 - hy * 4},${eyp - hy * 8 + hx * 4} ${exp - hx * 8 + hy * 4},${eyp - hy * 8 - hx * 4}`;
        const on = touches(l);
        const dim = focus !== null && !on;
        const color = l.cyclic ? "var(--critical)" : on ? "var(--accent-strong)" : "var(--line-strong)";
        return (
          <g key={`${l.source}>${l.target}`} opacity={dim ? 0.18 : 1}>
            <path d={`M${sxp},${syp} Q${cx},${cy} ${exp},${eyp}`} fill="none" stroke={color} strokeWidth={Math.min(3, 1 + Math.log2(l.weight + 1) * 0.45)} strokeDasharray={l.cyclic ? "5 3" : undefined} />
            <polygon points={arrow} fill={color} />
          </g>
        );
      })}
      {nodes.map((n) => {
        const p = positions.get(n.id);
        if (!p) return null;
        const r = radius(n);
        const selected = n.id === selectedId;
        const dim = focus !== null && !neighbours.has(n.id);
        return (
          <g
            key={n.id}
            role="button"
            tabIndex={0}
            aria-pressed={selected}
            aria-label={`${n.label}, ${n.groupLabel} layer, ${n.size.toLocaleString("en")} lines`}
            opacity={dim ? 0.3 : 1}
            style={{ cursor: "pointer" }}
            onClick={(e) => {
              e.stopPropagation();
              onSelect(selected ? null : n.id);
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onSelect(selected ? null : n.id);
              }
            }}
            onPointerEnter={() => setHover(n.id)}
            onPointerLeave={() => setHover(null)}
            onFocus={() => setHover(n.id)}
            onBlur={() => setHover(null)}
          >
            <circle cx={p.x} cy={p.y} r={r} fill={SERIES[n.group % SERIES.length]} stroke={selected ? "var(--fg)" : "var(--surface)"} strokeWidth={selected ? 3 : 2} />
            <text x={p.x} y={p.y + r + 16} textAnchor="middle" fontSize={14} fill="var(--fg)" stroke="var(--surface)" strokeWidth={3} paintOrder="stroke" fontFamily="var(--font-mono)">
              {n.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
