export interface GraphEdge {
  source: string;
  target: string;
}

/** Strongly connected components with more than one member (Tarjan). Deterministic order. */
export function findCycles(nodeIds: readonly string[], edges: readonly GraphEdge[]): string[][] {
  const adjacency = new Map<string, string[]>();
  for (const id of nodeIds) adjacency.set(id, []);
  for (const e of edges) {
    if (e.source === e.target) continue;
    adjacency.get(e.source)?.push(e.target);
  }

  let counter = 0;
  const index = new Map<string, number>();
  const low = new Map<string, number>();
  const onStack = new Set<string>();
  const stack: string[] = [];
  const result: string[][] = [];

  const visit = (v: string): void => {
    index.set(v, counter);
    low.set(v, counter);
    counter += 1;
    stack.push(v);
    onStack.add(v);
    for (const w of adjacency.get(v) ?? []) {
      if (!index.has(w)) {
        visit(w);
        low.set(v, Math.min(low.get(v) ?? 0, low.get(w) ?? 0));
      } else if (onStack.has(w)) {
        low.set(v, Math.min(low.get(v) ?? 0, index.get(w) ?? 0));
      }
    }
    if (low.get(v) === index.get(v)) {
      const component: string[] = [];
      let w: string | undefined;
      do {
        w = stack.pop();
        if (w === undefined) break;
        onStack.delete(w);
        component.push(w);
      } while (w !== v);
      if (component.length > 1) result.push(component.sort());
    }
  };

  for (const id of nodeIds) if (!index.has(id)) visit(id);
  return result.sort((a, b) => (a[0] ?? "").localeCompare(b[0] ?? ""));
}

export interface Positioned {
  id: string;
  x: number;
  y: number;
}

/**
 * Small deterministic force-directed layout (repulsion + spring attraction + centring).
 * Initial positions sit on a circle so the result is identical on every render.
 */
export function forceLayout(
  nodeIds: readonly string[],
  edges: readonly GraphEdge[],
  width: number,
  height: number,
  iterations = 260,
): Positioned[] {
  const n = nodeIds.length;
  if (n === 0) return [];
  const cx = width / 2;
  const cy = height / 2;
  const radius = Math.min(width, height) * 0.36;
  const pos = nodeIds.map((id, i) => ({
    id,
    x: cx + radius * Math.cos((2 * Math.PI * i) / n),
    y: cy + radius * Math.sin((2 * Math.PI * i) / n),
    vx: 0,
    vy: 0,
  }));
  const indexOf = new Map(nodeIds.map((id, i) => [id, i] as const));
  const links = edges
    .map((e) => [indexOf.get(e.source), indexOf.get(e.target)] as const)
    .filter((l): l is readonly [number, number] => l[0] !== undefined && l[1] !== undefined && l[0] !== l[1]);

  const ideal = Math.sqrt((width * height) / n) * 0.62;
  for (let step = 0; step < iterations; step++) {
    const cooling = 1 - step / iterations;
    for (let i = 0; i < n; i++) {
      const a = pos[i];
      if (!a) continue;
      for (let j = i + 1; j < n; j++) {
        const b = pos[j];
        if (!b) continue;
        let dx = a.x - b.x;
        let dy = a.y - b.y;
        let dist = Math.hypot(dx, dy);
        if (dist < 0.01) {
          dx = 0.01 * (i + 1);
          dy = 0.01 * (j + 1);
          dist = Math.hypot(dx, dy);
        }
        const force = (ideal * ideal) / dist;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        a.vx += fx;
        a.vy += fy;
        b.vx -= fx;
        b.vy -= fy;
      }
    }
    for (const [si, ti] of links) {
      const a = pos[si];
      const b = pos[ti];
      if (!a || !b) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.max(Math.hypot(dx, dy), 0.01);
      const force = (dist * dist) / ideal;
      const fx = (dx / dist) * force;
      const fy = (dy / dist) * force;
      a.vx += fx;
      a.vy += fy;
      b.vx -= fx;
      b.vy -= fy;
    }
    for (const p of pos) {
      p.vx += (cx - p.x) * 0.9;
      p.vy += (cy - p.y) * 0.9;
      const speed = Math.hypot(p.vx, p.vy) || 1;
      const limit = 14 * cooling + 0.5;
      const scale = Math.min(speed, limit) / speed;
      p.x += p.vx * scale;
      p.y += p.vy * scale;
      p.vx = 0;
      p.vy = 0;
    }
  }

  // Fit into the viewport with a margin.
  const margin = 48;
  const xs = pos.map((p) => p.x);
  const ys = pos.map((p) => p.y);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);
  const sx = (width - margin * 2) / Math.max(maxX - minX, 1);
  const sy = (height - margin * 2) / Math.max(maxY - minY, 1);
  return pos.map((p) => ({
    id: p.id,
    x: margin + (p.x - minX) * sx,
    y: margin + (p.y - minY) * sy,
  }));
}
