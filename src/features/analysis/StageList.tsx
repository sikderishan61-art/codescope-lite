import { CheckCircle2, CircleDashed, Loader2, MinusCircle, XCircle } from "lucide-react";
import type { AnalysisStage, StageStatus } from "@/domain/types";
import { formatDuration } from "@/shared/lib/format";
import { cn } from "@/shared/lib/cn";

const META: Record<StageStatus, { icon: React.ReactNode; label: string; tone: string }> = {
  pending: { icon: <CircleDashed aria-hidden className="size-4" />, label: "Pending", tone: "text-subtle" },
  running: { icon: <Loader2 aria-hidden className="size-4 animate-spin" />, label: "Running", tone: "text-accent-strong" },
  done: { icon: <CheckCircle2 aria-hidden className="size-4" />, label: "Done", tone: "text-good-text" },
  failed: { icon: <XCircle aria-hidden className="size-4" />, label: "Failed", tone: "text-critical-text" },
  skipped: { icon: <MinusCircle aria-hidden className="size-4" />, label: "Skipped", tone: "text-subtle" },
};

/** Ordered pipeline stages for one analysis run. */
export function StageList({ stages }: { stages: AnalysisStage[] }) {
  return (
    <ol className="divide-y divide-line">
      {stages.map((s) => {
        const m = META[s.status];
        return (
          <li key={s.id} className="flex items-center gap-3 py-2.5 text-[13px]">
            <span className={cn("shrink-0", m.tone)}>{m.icon}</span>
            <span className="min-w-0 flex-1">
              <span className={cn("block", s.status === "pending" || s.status === "skipped" ? "text-muted" : "text-fg")}>{s.label}</span>
              {s.detail ? <span className="block text-xs text-muted">{s.detail}</span> : null}
            </span>
            <span className="sr-only">{m.label}</span>
            <span className="tnum shrink-0 text-xs text-muted">{formatDuration(s.durationMs)}</span>
          </li>
        );
      })}
    </ol>
  );
}
