import type { ReactNode } from "react";
import { AlertTriangle, CheckCircle2, CircleSlash, Info, MinusCircle, XCircle } from "lucide-react";
import type { ToolState, ToolStatus } from "@/domain/types";
import { Badge, type BadgeTone } from "./Badge";
import { cn } from "@/shared/lib/cn";

const toolMeta: Record<ToolState, { tone: BadgeTone; label: string; icon: ReactNode }> = {
  ok: { tone: "good", label: "Ran", icon: <CheckCircle2 aria-hidden className="size-3" /> },
  partial: { tone: "warn", label: "Partly ran", icon: <AlertTriangle aria-hidden className="size-3" /> },
  missing: { tone: "serious", label: "Not installed", icon: <XCircle aria-hidden className="size-3" /> },
  failed: { tone: "critical", label: "Failed", icon: <XCircle aria-hidden className="size-3" /> },
  disabled: { tone: "neutral", label: "Disabled", icon: <MinusCircle aria-hidden className="size-3" /> },
  not_applicable: { tone: "neutral", label: "Not needed", icon: <CircleSlash aria-hidden className="size-3" /> },
};

const toolLabel: Record<string, string> = { ruff: "Ruff (Python lint)", eslint: "ESLint (JavaScript/TypeScript lint)" };

/** True when a tool that should have run did not (fully) run. */
export const toolProblem = (t: ToolStatus) => t.state === "missing" || t.state === "failed" || t.state === "partial";

export function ToolStatusList({ tools, className }: { tools: ToolStatus[]; className?: string }) {
  if (tools.length === 0) return null;
  return (
    <ul className={cn("divide-y divide-line", className)}>
      {tools.map((t) => {
        const m = toolMeta[t.state];
        return (
          <li key={t.name} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 px-4 py-3">
            <div className="min-w-0">
              <p className="text-[13px] font-medium text-fg">{toolLabel[t.name] ?? t.name}</p>
              {t.version ? <p className="font-mono text-xs text-muted">{t.version}</p> : null}
              {t.detail ? <p className="mt-1 max-w-prose text-xs text-muted">{t.detail}</p> : null}
              {t.state === "ok" || t.state === "partial" ? <p className="mt-1 text-xs text-muted">{t.filesChecked} file{t.filesChecked === 1 ? "" : "s"} checked{t.filesNotChecked ? `, ${t.filesNotChecked} not checked` : ""}</p> : null}
            </div>
            <Badge tone={m.tone} icon={m.icon}>{m.label}</Badge>
          </li>
        );
      })}
    </ul>
  );
}

/** Prominent notice shown when results are incomplete. Never hidden behind a tab. */
export function IncompleteAnalysisBanner({ tools, warnings }: { tools: ToolStatus[]; warnings?: string[] }) {
  const problems = tools.filter(toolProblem);
  if (problems.length === 0 && !(warnings && warnings.length)) return null;
  return (
    <div role="status" className="flex gap-3 rounded-lg border border-warn-text/30 bg-warn-soft p-3 text-[13px] text-warn-text">
      <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0">
        <p className="font-medium">This analysis is incomplete</p>
        <ul className="mt-1 list-disc space-y-0.5 pl-4">
          {problems.map((t) => <li key={t.name}><strong>{t.name}</strong>: {t.detail ?? t.state}</li>)}
          {problems.length === 0 ? warnings?.slice(0, 3).map((w) => <li key={w}>{w}</li>) : null}
        </ul>
        <p className="mt-1">Categories that depend on a missing tool are shown as “Not measured” and left out of the health score.</p>
      </div>
    </div>
  );
}

export function LimitationsNote({ items, title = "What this analysis does not cover", className }: { items: string[]; title?: string; className?: string }) {
  if (items.length === 0) return null;
  return (
    <div className={cn("flex gap-3 rounded-lg border border-line bg-surface p-3 text-[13px] text-muted", className)}>
      <Info aria-hidden className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0">
        <p className="font-medium text-fg">{title}</p>
        <ul className="mt-1 list-disc space-y-0.5 pl-4">{items.map((n) => <li key={n}>{n}</li>)}</ul>
      </div>
    </div>
  );
}

export const NotMeasured = ({ children = "Not measured" }: { children?: ReactNode }) => <span className="text-subtle">{children}</span>;
