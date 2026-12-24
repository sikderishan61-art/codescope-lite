import { useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { History } from "lucide-react";
import type { AnalysisRun, RunStatus, RunTrigger } from "@/domain/types";
import { RepoGate } from "@/app/RepoData";
import { useData } from "@/data/DataProvider";
import { useResource } from "@/shared/hooks/useResource";
import { BarChart } from "@/shared/charts/BarChart";
import { LineChart } from "@/shared/charts/LineChart";
import { formatDuration, formatRelative, shortSha } from "@/shared/lib/format";
import { RunStatusBadge } from "@/shared/ui/Badge";
import { Button } from "@/shared/ui/Button";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { type Column, DataTable } from "@/shared/ui/DataTable";
import { SearchInput, Select } from "@/shared/ui/fields";
import { PageHeader } from "@/shared/ui/PageHeader";
import { DashboardSkeleton, EmptyState, ErrorState } from "@/shared/ui/states";

export function HistoryPage() {
  return (
    <>
      <PageHeader title="History" description="Every analysis run for this repository, newest first." />
      <RepoGate skeleton={<DashboardSkeleton cards={0} />}>{(repo) => <HistoryBody key={repo.id} repoId={repo.id} />}</RepoGate>
    </>
  );
}

function HistoryBody({ repoId }: { repoId: string }) {
  const { source } = useData();
  const runs = useResource((signal) => source.listRuns(repoId, { signal }), [source, repoId]);
  if (runs.status === "loading") return <DashboardSkeleton cards={0} />;
  if (runs.status === "error") return <Card><ErrorState error={runs.error} onRetry={runs.reload} /></Card>;
  if (runs.data.length === 0) {
    return <Card><EmptyState icon={<History />} title="No runs yet" description="Runs appear here after the first analysis starts." /></Card>;
  }
  return <HistoryView runs={runs.data} />;
}

function HistoryView({ runs }: { runs: AnalysisRun[] }) {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<RunStatus | "all">("all");
  const [trigger, setTrigger] = useState<RunTrigger | "all">("all");

  const succeeded = useMemo(() => runs.filter((r) => r.status === "succeeded" && r.healthScore !== null).reverse(), [runs]);
  const previousScore = useMemo(() => {
    const map = new Map<string, number | null>();
    succeeded.forEach((r, i) => map.set(r.id, i === 0 ? null : (succeeded[i - 1]?.healthScore ?? null)));
    return map;
  }, [succeeded]);

  const rows = runs.filter((r) => {
    if (status !== "all" && r.status !== status) return false;
    if (trigger !== "all" && r.trigger !== trigger) return false;
    const q = query.trim().toLowerCase();
    return !q || (r.commitSha ?? "").startsWith(q) || (r.branch ?? "").toLowerCase().includes(q) || r.id.toLowerCase().includes(q);
  });

  const columns: Column<AnalysisRun>[] = [
    { id: "run", header: "Run", sortValue: (r) => Date.parse(r.startedAt), cell: (r) => <span className="font-mono text-xs text-fg">{r.id.replace(/^run_/, "")}</span> },
    { id: "status", header: "Status", sortValue: (r) => r.status, cell: (r) => <RunStatusBadge status={r.status} /> },
    { id: "commit", header: "Commit", hideBelow: "sm", cell: (r) => <code>{shortSha(r.commitSha)}</code> },
    { id: "branch", header: "Branch", hideBelow: "lg", sortValue: (r) => r.branch ?? "", cell: (r) => r.branch ?? <span className="text-subtle">—</span> },
    { id: "trigger", header: "Trigger", hideBelow: "lg", sortValue: (r) => r.trigger, cell: (r) => <span className="capitalize text-muted">{r.trigger}</span> },
    {
      id: "health",
      header: "Health",
      align: "right",
      sortValue: (r) => r.healthScore,
      cell: (r) => {
        if (r.healthScore === null) return <span className="text-subtle">—</span>;
        const prev = previousScore.get(r.id);
        const d = prev === null || prev === undefined ? null : r.healthScore - prev;
        return (
          <span className="inline-flex items-baseline gap-1.5">
            <span className="font-medium text-fg">{r.healthScore}</span>
            {d !== null && d !== 0 ? <span className={d > 0 ? "text-xs text-good-text" : "text-xs text-critical-text"}>{d > 0 ? "▲" : "▼"} {Math.abs(d)}<span className="sr-only">{d > 0 ? " improvement" : " regression"}</span></span> : null}
          </span>
        );
      },
    },
    { id: "issues", header: "Issues", align: "right", hideBelow: "md", sortValue: (r) => r.issuesFound, cell: (r) => r.issuesFound ?? <span className="text-subtle">—</span> },
    { id: "duration", header: "Duration", align: "right", hideBelow: "md", sortValue: (r) => r.durationMs, cell: (r) => formatDuration(r.durationMs) },
    { id: "started", header: "Started", sortValue: (r) => Date.parse(r.startedAt), cell: (r) => <span className="whitespace-nowrap text-muted">{formatRelative(r.startedAt)}</span> },
  ];

  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Health score by run" />
          <CardBody>
            {succeeded.length > 1 ? (
              <LineChart ariaLabel="Health score by analysis run" series={[{ id: "h", label: "Health score", color: "var(--s1)", points: succeeded.map((r) => ({ x: Date.parse(r.startedAt), y: r.healthScore as number })) }]} bounds={[0, 100]} height={180} />
            ) : (
              <p className="py-10 text-center text-[13px] text-muted">Needs at least two successful runs.</p>
            )}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Run duration" description="Seconds per run, oldest to newest. Failed runs are red." />
          <CardBody>
            <BarChart ariaLabel="Duration of each analysis run in seconds" height={180} data={[...runs].reverse().slice(-12).map((r, i) => ({ label: String(i + 1), value: Math.round((r.durationMs ?? 0) / 1000), color: r.status === "failed" ? "var(--critical)" : "var(--s1)", detail: r.status === "failed" ? "seconds (failed run)" : "seconds" }))} />
          </CardBody>
        </Card>
      </div>

      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b border-line p-3">
          <SearchInput value={query} onChange={setQuery} placeholder="Commit, branch or run id" label="Search runs" className="w-full sm:w-64" />
          <Select aria-label="Filter by status" value={status} onChange={(e) => setStatus(e.target.value as RunStatus | "all")} className="w-full sm:w-40">
            <option value="all">All statuses</option>
            <option value="succeeded">Succeeded</option>
            <option value="failed">Failed</option>
            <option value="running">Running</option>
          </Select>
          <Select aria-label="Filter by trigger" value={trigger} onChange={(e) => setTrigger(e.target.value as RunTrigger | "all")} className="w-full sm:w-40">
            <option value="all">All triggers</option>
            <option value="push">Push</option>
            <option value="schedule">Schedule</option>
            <option value="manual">Manual</option>
            <option value="api">API</option>
          </Select>
          <p className="tnum text-xs text-muted sm:ml-auto" aria-live="polite">{rows.length} of {runs.length} runs</p>
        </div>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(r) => r.id}
          caption="Analysis runs"
          defaultSort={{ columnId: "started", direction: "desc" }}
          pageSize={10}
          onRowActivate={(r) => navigate(`/history/${r.id}`)}
          empty={<EmptyState icon={<History />} title="No runs match" description="Adjust the filters to see more runs." action={<Button onClick={() => (setQuery(""), setStatus("all"), setTrigger("all"))}>Clear filters</Button>} />}
        />
      </Card>
    </div>
  );
}
