import type { ReactNode } from "react";
import { ArrowDownRight, ArrowUpRight, Minus } from "lucide-react";
import { cn } from "@/shared/lib/cn";
import { Skeleton } from "./states";
import { Sparkline } from "@/shared/charts/Sparkline";

export interface MetricDelta {
  /** Signed change versus the previous run. */
  value: number;
  /** Formatter for the absolute change. */
  format?: (abs: number) => string;
  /** Whether an increase is an improvement. */
  better: "higher" | "lower" | "neutral";
}

interface MetricCardProps {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  delta?: MetricDelta | null;
  trend?: number[];
  className?: string;
}

export function MetricCard({ label, value, hint, delta, trend, className }: MetricCardProps) {
  return (
    <div className={cn("flex min-w-0 flex-col rounded-lg border border-line bg-surface p-4", className)}>
      <p className="text-[13px] text-muted">{label}</p>
      <div className="mt-1.5 flex items-end justify-between gap-3">
        <p className="tnum text-2xl leading-8 font-semibold tracking-tight text-fg">{value}</p>
        {trend && trend.length > 1 ? <Sparkline values={trend} label={`${label} trend`} className="mb-1" /> : null}
      </div>
      <div className="mt-1 min-h-5 text-xs text-muted">
        {delta ? <DeltaText delta={delta} /> : null}
        {!delta && hint ? hint : null}
        {delta && hint ? <span className="ml-1.5">{hint}</span> : null}
      </div>
    </div>
  );
}

function DeltaText({ delta }: { delta: MetricDelta }) {
  const fmt = delta.format ?? ((n: number) => String(Math.round(n * 10) / 10));
  if (Math.abs(delta.value) < 0.05) {
    return (
      <span className="inline-flex items-center gap-1">
        <Minus aria-hidden className="size-3" /> No change
        <span className="sr-only"> since the previous run</span>
      </span>
    );
  }
  const up = delta.value > 0;
  const neutral = delta.better === "neutral";
  const improved = (up && delta.better === "higher") || (!up && delta.better === "lower");
  const Icon = up ? ArrowUpRight : ArrowDownRight;
  return (
    <span className={cn("inline-flex items-center gap-0.5 font-medium", neutral ? "text-muted" : improved ? "text-good-text" : "text-critical-text")}>
      <Icon aria-hidden className="size-3.5" />
      {fmt(Math.abs(delta.value))}
      <span className="sr-only">{up ? " increase" : " decrease"}{neutral ? "" : improved ? ", an improvement" : ", a regression"}, since the previous run</span>
      <span aria-hidden className="ml-1 font-normal text-muted">vs previous run</span>
    </span>
  );
}

export function MetricCardSkeleton() {
  return (
    <div className="rounded-lg border border-line bg-surface p-4">
      <Skeleton className="h-4 w-24" />
      <Skeleton className="mt-3 h-7 w-20" />
      <Skeleton className="mt-3 h-3 w-28" />
    </div>
  );
}
