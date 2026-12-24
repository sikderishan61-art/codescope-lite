import type { ReactNode } from "react";
import { AlertOctagon, AlertTriangle, CheckCircle2, CircleDashed, Info, Loader2, MinusCircle, XCircle } from "lucide-react";
import type { RunStatus, Severity } from "@/domain/types";
import { cn } from "@/shared/lib/cn";

export type BadgeTone = "neutral" | "accent" | "good" | "warn" | "serious" | "critical";

const tones: Record<BadgeTone, string> = {
  neutral: "bg-hover text-muted",
  accent: "bg-accent-soft text-accent-strong",
  good: "bg-good-soft text-good-text",
  warn: "bg-warn-soft text-warn-text",
  serious: "bg-serious-soft text-serious-text",
  critical: "bg-critical-soft text-critical-text",
};

export function Badge({ tone = "neutral", icon, children, className }: { tone?: BadgeTone; icon?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs leading-4 font-medium whitespace-nowrap", tones[tone], className)}>
      {icon}
      {children}
    </span>
  );
}

const severityMeta: Record<Severity, { tone: BadgeTone; label: string; icon: ReactNode }> = {
  critical: { tone: "critical", label: "Critical", icon: <AlertOctagon aria-hidden className="size-3" /> },
  serious: { tone: "serious", label: "Serious", icon: <AlertTriangle aria-hidden className="size-3" /> },
  warning: { tone: "warn", label: "Warning", icon: <AlertTriangle aria-hidden className="size-3" /> },
  info: { tone: "neutral", label: "Info", icon: <Info aria-hidden className="size-3" /> },
};

/** Status colour is always paired with an icon and a text label. */
export function SeverityBadge({ severity }: { severity: Severity }) {
  const m = severityMeta[severity];
  return (
    <Badge tone={m.tone} icon={m.icon}>
      {m.label}
    </Badge>
  );
}

export const severityLabel = (s: Severity) => severityMeta[s].label;

const runMeta: Record<RunStatus, { tone: BadgeTone; label: string; icon: ReactNode }> = {
  queued: { tone: "neutral", label: "Queued", icon: <CircleDashed aria-hidden className="size-3" /> },
  running: { tone: "accent", label: "Running", icon: <Loader2 aria-hidden className="size-3 animate-spin" /> },
  succeeded: { tone: "good", label: "Succeeded", icon: <CheckCircle2 aria-hidden className="size-3" /> },
  failed: { tone: "critical", label: "Failed", icon: <XCircle aria-hidden className="size-3" /> },
  cancelled: { tone: "neutral", label: "Cancelled", icon: <MinusCircle aria-hidden className="size-3" /> },
};

export function RunStatusBadge({ status }: { status: RunStatus }) {
  const m = runMeta[status];
  return (
    <Badge tone={m.tone} icon={m.icon}>
      {m.label}
    </Badge>
  );
}
