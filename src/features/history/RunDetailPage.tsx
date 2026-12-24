import { Link, useParams } from "react-router";
import { ArrowLeft } from "lucide-react";
import { RepoGate } from "@/app/RepoData";
import { StageList } from "@/features/analysis/StageList";
import { ApiError } from "@/shared/api/client";
import { useData } from "@/data/DataProvider";
import { useResource } from "@/shared/hooks/useResource";
import { formatCompact, formatDateTime, formatDuration, formatInt, shortSha } from "@/shared/lib/format";
import { RunStatusBadge } from "@/shared/ui/Badge";
import { LinkButton } from "@/shared/ui/Button";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { IncompleteAnalysisBanner, ToolStatusList } from "@/shared/ui/AnalysisNotices";
import { PageHeader } from "@/shared/ui/PageHeader";
import { ErrorState, LoadingBlock } from "@/shared/ui/states";

export function RunDetailPage() {
  const { runId = "" } = useParams();
  return <RepoGate skeleton={<LoadingBlock rows={4} />}>{(repo) => <RunDetail repoId={repo.id} runId={runId} />}</RepoGate>;
}

function RunDetail({ repoId, runId }: { repoId: string; runId: string }) {
  const { source } = useData();
  const run = useResource((signal) => source.getRun(repoId, runId, { signal }), [source, repoId, runId]);
  const back = (
    <Link to="/history" className="mb-3 inline-flex items-center gap-1 text-[13px] text-muted hover:text-fg">
      <ArrowLeft aria-hidden className="size-3.5" /> All runs
    </Link>
  );
  if (run.status === "loading") return <>{back}<LoadingBlock rows={4} /></>;
  if (run.status === "error") return <>{back}<Card><ErrorState error={run.error} onRetry={run.reload} {...(run.error instanceof ApiError && run.error.status === 404 ? { title: "Run not found" } : {})} /></Card></>;
  const r = run.data;
  const details: Array<[string, React.ReactNode]> = [
    ["Commit", <code key="c">{shortSha(r.commitSha)}</code>],
    ["Branch", r.branch ?? "—"],
    ...(r.engineVersion ? ([["Analyzer", <code key="v">{r.engineVersion}</code>]] as Array<[string, React.ReactNode]>) : []),
    ["Files analysed", r.filesAnalyzed === null ? "—" : formatInt(r.filesAnalyzed)],
    ["Lines of code", r.loc === null ? "—" : formatCompact(r.loc)],
    ["Issues found", r.issuesFound ?? "—"],
    ["Health score", r.healthScore ?? "—"],
  ];
  return (
    <>
      {back}
      <PageHeader title={`Run ${r.id.replace(/^run_/, "")}`} description={`${formatDateTime(r.startedAt)} · ${r.trigger} trigger`} actions={<RunStatusBadge status={r.status} />} />
      {r.status === "failed" && r.errorMessage ? (
        <div role="alert" className="mb-4 rounded-lg border border-critical/40 bg-critical-soft px-4 py-3 text-[13px]">
          <p className="font-medium text-critical-text">This run failed</p>
          <p className="mt-0.5 text-muted">{r.errorMessage}</p>
        </div>
      ) : null}
      {r.status === "succeeded" ? <div className="mb-4"><IncompleteAnalysisBanner tools={r.toolStatuses} warnings={r.degraded ? r.warnings : []} /></div> : null}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Pipeline" description={`Total ${formatDuration(r.durationMs)}`} />
          <CardBody><StageList stages={r.stages} /></CardBody>
          {r.toolStatuses.length ? <div className="border-t border-line"><ToolStatusList tools={r.toolStatuses} /></div> : null}
        </Card>
        <Card>
          <CardHeader title="Details" />
          <CardBody>
            <dl className="space-y-3 text-[13px]">
              {details.map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4">
                  <dt className="text-muted">{k}</dt>
                  <dd className="tnum text-fg">{v}</dd>
                </div>
              ))}
            </dl>
            {r.status === "failed" ? <LinkButton to="/analysis" variant="primary" className="mt-4 w-full">Go to Analysis to run again</LinkButton> : null}
          </CardBody>
        </Card>
      </div>
    </>
  );
}
