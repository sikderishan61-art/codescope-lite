import type { ReactNode } from "react";
import { AlertCircle, RefreshCw } from "lucide-react";
import { describeError } from "@/shared/lib/errors";
import { cn } from "@/shared/lib/cn";
import { Button } from "./Button";

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn("cs-skeleton", className)} />;
}

/** Generic page-level loading placeholder; announces itself to assistive tech. */
export function LoadingBlock({ label = "Loading", rows = 3, className }: { label?: string; rows?: number; className?: string }) {
  return (
    <div role="status" aria-live="polite" className={cn("space-y-3", className)}>
      <span className="sr-only">{label}…</span>
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-10 w-full" />
      ))}
    </div>
  );
}

export function EmptyState({ icon, title, description, action, className }: { icon?: ReactNode; title: string; description?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={cn("flex flex-col items-center px-6 py-14 text-center", className)}>
      {icon ? <div className="mb-3 grid size-10 place-items-center rounded-lg border border-line bg-raised text-muted [&_svg]:size-5">{icon}</div> : null}
      <h3 className="text-sm font-semibold text-fg">{title}</h3>
      {description ? <p className="mt-1 max-w-md text-[13px] text-muted">{description}</p> : null}
      {action ? <div className="mt-4 flex flex-wrap justify-center gap-2">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ error, onRetry, title, className }: { error: unknown; onRetry?: () => void; title?: string; className?: string }) {
  const d = describeError(error);
  return (
    <div role="alert" className={cn("flex flex-col items-center px-6 py-12 text-center", className)}>
      <div className="mb-3 grid size-10 place-items-center rounded-lg bg-critical-soft text-critical-text">
        <AlertCircle aria-hidden className="size-5" />
      </div>
      <h3 className="text-sm font-semibold text-fg">{title ?? d.title}</h3>
      <p className="mt-1 max-w-md text-[13px] text-muted">{d.message}</p>
      {d.hint ? <p className="mt-2 max-w-md text-[13px] text-muted">{renderHint(d.hint)}</p> : null}
      {onRetry ? (
        <Button className="mt-4" icon={<RefreshCw aria-hidden className="size-3.5" />} onClick={onRetry}>
          Try again
        </Button>
      ) : null}
    </div>
  );
}

/** Render `backtick` spans as <code>. */
function renderHint(hint: string): ReactNode {
  return hint.split(/(`[^`]+`)/g).map((part, i) => (part.startsWith("`") ? <code key={i}>{part.slice(1, -1)}</code> : part));
}

/** Generic dashboard-shaped loading placeholder: a row of metrics, a chart block and a table block. */
export function DashboardSkeleton({ cards = 4 }: { cards?: number }) {
  return (
    <div role="status" aria-live="polite" className="space-y-4">
      <span className="sr-only">Loading…</span>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: cards }, (_, i) => (
          <div key={i} className="rounded-lg border border-line bg-surface p-4">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="mt-3 h-7 w-20" />
            <Skeleton className="mt-3 h-3 w-28" />
          </div>
        ))}
      </div>
      <div className="rounded-lg border border-line bg-surface p-4">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="mt-4 h-48 w-full" />
      </div>
      <div className="rounded-lg border border-line bg-surface p-4">
        <Skeleton className="h-4 w-32" />
        <div className="mt-4 space-y-2">
          {Array.from({ length: 4 }, (_, i) => (
            <Skeleton key={i} className="h-8 w-full" />
          ))}
        </div>
      </div>
    </div>
  );
}
