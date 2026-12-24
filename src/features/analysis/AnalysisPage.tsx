import { Link } from "react-router";
import type { AnalysisRun, Repository } from "@/domain/types";
import { useData } from "@/data/DataProvider";
import { RepoGate } from "@/app/RepoData";
import { useRepositories } from "@/data/RepositoryContext";
import { usePolling } from "@/shared/hooks/useMisc";
import { useResource } from "@/shared/hooks/useResource";
import { StackedBar } from "@/shared/charts/Bars";
import { SERIES } from "@/shared/charts/utils";
import { formatCompact, formatDate, formatDateTime, formatDuration, formatInt, formatRelative, shortSha } from "@/shared/lib/format";
import { Badge, RunStatusBadge } from "@/shared/ui/Badge";
import { IncompleteAnalysisBanner, ToolStatusList } from "@/shared/ui/AnalysisNotices";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { PageHeader } from "@/shared/ui/PageHeader";
import { EmptyState, ErrorState, LoadingBlock, Skeleton } from "@/shared/ui/states";
import { Play } from "lucide-react";
import { RunAnalysisButton } from "./RunAnalysisButton";
import { StageList } from "./StageList";
import { useStartAnalysis } from "./useStartAnalysis";
import { Button } from "@/shared/ui/Button";

export function AnalysisPage() {
  return (
    <>
      <PageHeader title="Analysis" description="Run an analysis and follow it stage by stage." actions={<RunAnalysisButton />} />
      <RepoGate skeleton={<LoadingBlock rows={4} />}>{(repo) => <AnalysisBody key={repo.id} repo={repo} />}</RepoGate>
    </>
  );
}

function AnalysisBody({ repo }: { repo: Repository }) {
  const { source } = useData();
  const { reload: reloadRepos } = useRepositories();
  const runs = useResource((signal) => source.listRuns(repo.id, { signal }), [source, repo.id, repo.latestRunId]);
  const analyzing = repo.status === "analyzing";

  // While a run is in flight, refresh the run list and the repository status together.
  usePolling(() => {
    runs.reload();
    reloadRepos();
  }, 1500, analyzing);

  const latest = runs.status === "success" ? runs.data[0] : undefined;

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="space-y-4 lg:col-span-2">
        <Card aria-labelledby="run-title">
          <CardHeader id="run-title" title={analyzing ? "Analysis in progress" : "Latest run"} actions={latest ? <RunStatusBadge status={latest.status} /> : undefined} />
          <CardBody>
            {runs.status === "loading" ? (
              <LoadingBlock label="Loading runs" rows={3} />
            ) : runs.status === "error" ? (
              <ErrorState error={runs.error} onRetry={runs.reload} className="py-6" />
            ) : !latest ? (
              <NoRuns repo={repo} />
            ) : (
              <RunDetail run={latest} />
            )}
          </CardBody>
        </Card>
        {runs.status === "success" && runs.data.length > 1 ? <PreviousRuns runs={runs.data.slice(1, 6)} /> : null}
      </div>

      <div className="space-y-4">
        <RepositoryCard repo={repo} />
        <ConfigCard />
      </div>
    </div>
  );
}

function NoRuns({ repo }: { repo: Repository }) {
  const { start, starting } = useStartAnalysis();
  return (
    <EmptyState
      className="py-8"
      icon={<Play />}
      title="This repository hasn't been analyzed"
      description="Running an analysis parses every source file and computes complexity, dependencies and health."
      action={<Button variant="primary" icon={<Play aria-hidden className="size-3.5" />} loading={starting} onClick={() => void start(repo)}>Run first analysis</Button>}
    />
  );
}

function RunDetail({ run }: { run: AnalysisRun }) {
  const done = run.stages.filter((s) => s.status === "done").length;
  const pct = Math.round((done / run.stages.length) * 100);
  return (
    <div className="space-y-4">
      {run.status === "running" ? (
        <div>
          <div className="mb-1.5 flex justify-between text-xs text-muted">
            <span>{done} of {run.stages.length} stages complete</span>
            <span className="tnum">{pct}%</span>
          </div>
          <div role="progressbar" aria-label="Analysis progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} className="h-1.5 overflow-hidden rounded-full bg-hover">
            <div className="h-full rounded-full bg-accent transition-[width] duration-500" style={{ width: `${Math.max(pct, 4)}%` }} />
          </div>
        </div>
      ) : null}
      {run.status === "failed" && run.errorMessage ? (
        <div role="alert" className="rounded-md border border-critical/40 bg-critical-soft px-3 py-2.5 text-[13px] text-fg">
          <p className="font-medium text-critical-text">Run failed</p>
          <p className="mt-0.5 text-muted">{run.errorMessage}</p>
        </div>
      ) : null}
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-[13px] sm:grid-cols-4">
        <Fact label="Commit"><code>{shortSha(run.commitSha)}</code></Fact>
        <Fact label="Branch">{run.branch ?? "—"}</Fact>
        <Fact label="Started">{formatRelative(run.startedAt)}</Fact>
        <Fact label="Duration">{formatDuration(run.durationMs)}</Fact>
        {run.status === "succeeded" ? (
          <>
            <Fact label="Files">{run.filesAnalyzed === null ? "—" : formatInt(run.filesAnalyzed)}</Fact>
            <Fact label="Lines">{run.loc === null ? "—" : formatCompact(run.loc)}</Fact>
            <Fact label="Issues">{run.issuesFound ?? "—"}</Fact>
            <Fact label="Health">{run.healthScore ?? "—"}</Fact>
          </>
        ) : null}
      </dl>
      {run.status === "succeeded" ? <IncompleteAnalysisBanner tools={run.toolStatuses} warnings={run.degraded ? run.warnings : []} /> : null}
      <StageList stages={run.stages} />
      {run.status === "succeeded" && run.toolStatuses.length ? <div className="rounded-md border border-line"><ToolStatusList tools={run.toolStatuses} /></div> : null}
      <Link to={`/history/${run.id}`} className="inline-block text-[13px] text-accent-strong hover:underline">View run details</Link>
    </div>
  );
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="tnum mt-0.5 text-fg">{children}</dd>
    </div>
  );
}

function PreviousRuns({ runs }: { runs: AnalysisRun[] }) {
  return (
    <Card>
      <CardHeader title="Previous runs" actions={<Link to="/history" className="text-[13px] text-accent-strong hover:underline">All history</Link>} />
      <ul className="divide-y divide-line">
        {runs.map((r) => (
          <li key={r.id}>
            <Link to={`/history/${r.id}`} className="flex items-center gap-3 px-4 py-2.5 text-[13px] hover:bg-hover">
              <RunStatusBadge status={r.status} />
              <code className="bg-transparent p-0">{shortSha(r.commitSha)}</code>
              <span className="ml-auto text-muted">{formatRelative(r.startedAt)}</span>
              <span className="tnum w-8 text-right text-fg">{r.healthScore ?? "—"}</span>
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function RepositoryCard({ repo }: { repo: Repository }) {
  return (
    <Card>
      <CardHeader title="Repository" />
      <CardBody className="space-y-4 text-[13px]">
        <dl className="space-y-2.5">
          <Fact label="Name">{repo.name}</Fact>
          <Fact label="Default branch">{repo.defaultBranch ?? "—"}</Fact>
          <Fact label="Added">{formatDate(repo.addedAt)}</Fact>
          <Fact label="Last analyzed">{repo.lastAnalyzedAt ? formatDateTime(repo.lastAnalyzedAt) : "Never"}</Fact>
        </dl>
        {repo.languages.length ? <StackedBar ariaLabel="Languages by lines of code" segments={repo.languages.map((l, i) => ({ id: l.language, label: l.language, value: l.loc, color: SERIES[i] ?? "var(--axis)", valueLabel: formatCompact(l.loc) }))} /> : null}
      </CardBody>
    </Card>
  );
}

function ConfigCard() {
  const { source } = useData();
  const settings = useResource((signal) => source.getSettings({ signal }), [source]);
  return (
    <Card>
      <CardHeader title="Configuration" actions={<Link to="/settings" className="text-[13px] text-accent-strong hover:underline">Edit</Link>} />
      <CardBody className="text-[13px]">
        {settings.status === "loading" ? (
          <div className="space-y-2"><Skeleton className="h-4 w-full" /><Skeleton className="h-4 w-2/3" /></div>
        ) : settings.status === "error" ? (
          <p className="text-muted">Analysis settings couldn't be loaded.</p>
        ) : (
          <dl className="space-y-2.5">
            <Fact label="Complexity threshold">{settings.data.analysis.complexityThreshold}</Fact>
            <Fact label="Schedule"><Badge>{settings.data.analysis.schedule === "off" ? "Manual only" : settings.data.analysis.schedule}</Badge></Fact>
            <Fact label="Excluded paths"><span className="font-mono text-xs break-all">{settings.data.analysis.excludePatterns.join(", ") || "None"}</span></Fact>
          </dl>
        )}
      </CardBody>
    </Card>
  );
}
