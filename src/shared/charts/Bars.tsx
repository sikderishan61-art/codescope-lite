import type { ReactNode } from "react";
import { cn } from "@/shared/lib/cn";

export interface BarListItem {
  id: string;
  label: ReactNode;
  value: number;
  valueLabel: string;
  color?: string;
}

/** Horizontal ranked bars built from HTML so labels wrap and reflow on small screens. */
export function BarList({ items, max, className }: { items: BarListItem[]; max?: number; className?: string }) {
  const top = max ?? Math.max(...items.map((i) => i.value), 1);
  return (
    <ul className={cn("space-y-2.5", className)}>
      {items.map((i) => (
        <li key={i.id}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-[13px]">
            <span className="min-w-0 truncate text-fg">{i.label}</span>
            <span className="tnum shrink-0 text-muted">{i.valueLabel}</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-hover" role="presentation">
            <div className="h-full rounded-full" style={{ width: `${Math.max(2, (i.value / top) * 100)}%`, background: i.color ?? "var(--s1)" }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

export interface StackSegment {
  id: string;
  label: string;
  value: number;
  color: string;
  valueLabel?: string;
}

/** Single part-to-whole bar with a legend that names every segment (identity is never colour-only). */
export function StackedBar({ segments, ariaLabel }: { segments: StackSegment[]; ariaLabel: string }) {
  const total = segments.reduce((a, s) => a + s.value, 0) || 1;
  return (
    <div>
      <div role="img" aria-label={ariaLabel} className="flex h-2.5 gap-0.5 overflow-hidden rounded-full">
        {segments
          .filter((s) => s.value > 0)
          .map((s) => (
            <div key={s.id} style={{ width: `${(s.value / total) * 100}%`, background: s.color }} title={`${s.label}: ${s.valueLabel ?? s.value}`} />
          ))}
      </div>
      <ul className="mt-3 grid grid-cols-1 gap-x-6 gap-y-1.5 text-[13px] sm:grid-cols-2">
        {segments.map((s) => (
          <li key={s.id} className="flex items-center justify-between gap-3">
            <span className="inline-flex min-w-0 items-center gap-2 text-muted">
              <span aria-hidden className="size-2 shrink-0 rounded-sm" style={{ background: s.color }} />
              <span className="truncate">{s.label}</span>
            </span>
            <span className="tnum text-fg">{s.valueLabel ?? s.value}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
