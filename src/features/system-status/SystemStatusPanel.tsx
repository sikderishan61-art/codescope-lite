import type { SystemStatus } from "./useSystemStatus";
import { Button } from "@/shared/ui/Button";

interface Props {
  status: SystemStatus;
  onRefresh: () => void;
}

export function SystemStatusPanel({ status, onRefresh }: Props) {
  return (
    <section aria-labelledby="status-heading" className="rounded-lg border border-line bg-surface">
      <header className="flex items-center justify-between gap-4 border-b border-line px-4 py-3">
        <div>
          <h2 id="status-heading" className="text-sm font-semibold">System status</h2>
          <p className="mt-0.5 text-[13px] text-muted">Live health of the backend, database and analyzer.</p>
        </div>
        <Button size="sm" onClick={onRefresh}>Check again</Button>
      </header>

      {status.phase === "loading" && (
        <p role="status" className="px-4 py-6 text-[13px] text-muted">Checking the backend…</p>
      )}

      {status.phase === "error" && (
        <div role="alert" className="px-4 py-6 text-[13px]">
          <p className="font-medium text-critical-text">Backend unreachable</p>
          <p className="mt-1 text-muted">
            {status.message} Start it with <code>uvicorn app.main:app --reload</code> from the <code>backend</code> folder.
          </p>
        </div>
      )}

      {status.phase === "ready" && (
        <dl className="divide-y divide-line text-[13px]">
          <Row label="Service" value={`${status.liveness.service} ${status.liveness.version}`} ok />
          <Row label="Environment" value={status.liveness.environment} ok />
          {Object.entries(status.readiness.components).map(([name, component]) => (
            <Row key={name} label={name.charAt(0).toUpperCase() + name.slice(1)} value={component.detail ?? component.status} ok={component.status === "ok"} />
          ))}
        </dl>
      )}
    </section>
  );
}

function Row({ label, value, ok }: { label: string; value: string; ok: boolean }) {
  return (
    <div className="flex items-center justify-between gap-4 px-4 py-2.5">
      <dt className="flex items-center gap-2">
        <span aria-hidden className={`inline-block size-2 rounded-full ${ok ? "bg-good" : "bg-critical"}`} />
        {label}
      </dt>
      <dd className="text-muted">
        <span className="sr-only">{ok ? "Healthy: " : "Failing: "}</span>
        {value}
      </dd>
    </div>
  );
}
