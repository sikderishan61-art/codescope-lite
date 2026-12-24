import { useEffect, useRef, useState, type RefObject } from "react";

/** Measure an element's width (px) and keep it updated. Falls back to `fallback` before layout. */
export function useElementWidth<T extends HTMLElement>(fallback = 320): [RefObject<T | null>, number] {
  const ref = useRef<T | null>(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const apply = () => {
      const w = el.getBoundingClientRect().width;
      if (w > 0) setWidth(Math.floor(w));
    };
    apply();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(apply);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width];
}

/** "Nice" axis tick values covering [min, max]. */
export function niceTicks(min: number, max: number, count = 4, cover = false): number[] {
  if (min === max) return [min];
  const range = max - min;
  const rough = range / count;
  const pow = Math.pow(10, Math.floor(Math.log10(rough)));
  const frac = rough / pow;
  const step = (frac < 1.5 ? 1 : frac < 3 ? 2 : frac < 7 ? 5 : 10) * pow;
  const start = Math.ceil(min / step) * step;
  const ticks: number[] = [];
  const end = cover ? Math.ceil(max / step - 1e-9) * step : max;
  for (let v = start; v <= end + step * 1e-6; v += step) ticks.push(Math.round(v / step) * step);
  return ticks;
}

export const linear = (d0: number, d1: number, r0: number, r1: number) => (v: number) => d0 === d1 ? (r0 + r1) / 2 : r0 + ((v - d0) / (d1 - d0)) * (r1 - r0);

/** Categorical series colours in fixed order (never cycled past 8). */
export const SERIES = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)", "var(--s6)", "var(--s7)", "var(--s8)"] as const;

export const toneColor = (tone: "good" | "warn" | "serious" | "critical") => `var(--${tone})`;

export const axisText = { fill: "var(--muted)", fontSize: 11 } as const;
