import { Link } from "react-router";
import type { Overview, Severity } from "@/domain/types";
import { RepoData } from "@/app/RepoData";
import { RunAnalysisButton } from "@/features/analysis/RunAnalysisButton";
import { LineChart } from "@/shared/charts/LineChart";
import { ScoreRing } from "@/shared/charts/ScoreRing";
import { StackedBar } from "@/shared/charts/Bars";
import { SERIES } from "@/shared/charts/utils";
import { formatCompact, formatInt, formatRelative, gradeFor, shortSha, truncateMiddle } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/Badge";
import { LimitationsNote, NotMeasured } from "@/shared/ui/AnalysisNotices";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { type Column, DataTable } from "@/shared/ui/DataTable";
import { MetricCard } from "@/shared/ui/MetricCard";
import { PageHeader } from "@/shared/ui/PageHeader";
import { DashboardSkeleton } from "@/shared/ui/states";
import type { Hotspot } from "@/domain/types";

const SEVERITY_COLOR: Record<Severity, string> = { critical: "var(--critical)", serious: "var(--serious)", warning: "var(--warn)", info: "var(--axis)" };
const SEVERITY_LABEL: Record<Severity, string> = { critical: "Critical", serious: "Serious", warning: "Warning", info: "Info" };

const hotspotColumns: Column<Hotspot>[] = [
  { id: "path", header: "File", cell: (h) => <code className="bg-transparent p-0 text-[12px] text-fg" title={h.path}>{truncateMiddle(h.path, 56)}</code>, sortValue: (h) => h.path },
  { id: "commits", header: "Commits (90d)", align: "right", cell: (h) => h.commits90d, sortValue: (h) => h.commits90d, hideBelow: "sm" },
  { id: "cyc", header: "Max complexity", align: "right", cell: (h) => h.cyclomaticMax, sortValue: (h) => h.cyclomaticMax },
  { id: "loc", header: "Lines", align: "right", cell: (h) => formatInt(h.loc), sortValue: (h) => h.loc, hideBelow: "md" },
  { id: "score", header: "Hotspot score", align: "right", cell: (h) => <span className="font-medium text-fg">{h.score}</span>, sortValue: (h) => h.score },
];

export function OverviewPage() {
  return (
    <RepoData load={(s, r, signal) => s.getOverview(r.id, { signal })} skeleton={<><PageHeader title="Overview" /><DashboardSkeleton /></>}>
      {(o, repo) => (
        <>
          <PageHeader
            title="Overview"
            description={
              <>
                Latest analysis of <span className="text-fg">{repo.name}</span> · {o.commitSha ? <><code>{shortSha(o.commitSha)}</code>{o.branch ? <> on {o.branch}</> : null} · </> : null}{formatRelative(o.analyzedAt)}
              </>
            }
            actions={<RunAnalysisButton />}
          />
          <OverviewBody o={o} />
        </>
      )}
    </RepoData>
  );
}

function OverviewBody({ o }: { o: Overview }) {
  const m = o.metrics;
  const p = o.previous;
  const delta = (cur: number | null, prev: number | null | undefined, better: "higher" | "lower" | "neutral", digits = 0) => (cur === null || prev === undefined || prev === null ? null : { value: cur - prev, better, format: (n: number) => n.toFixed(digits) });

  return (
    <div className="space-y-4">
      {o.degraded ? <div role="status" className="rounded-lg border border-warn-text/30 bg-warn-soft p-3 text-[13px] text-warn-text">Some checks did not run or could not be measured, so the score covers fewer categories. <Link to="/health" className="underline">See the details</Link>.</div> : null}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="flex flex-col items-center justify-center gap-3 p-6">
          <ScoreRing score={o.healthScore} grade={gradeFor(o.healthScore)} />
          <div className="text-center">
            <p className="text-[13px] text-muted">Code health · grade {gradeFor(o.healthScore)}</p>
            <p className="mt-1 text-xs text-muted">
              {o.healthDelta === null ? "First analysis" : o.healthDelta === 0 ? "No change vs previous run" : `${o.healthDelta > 0 ? "+" : "−"}${Math.abs(o.healthDelta)} vs previous run`}
            </p>
          </div>
          <Link to="/health" className="text-[13px] text-accent-strong hover:underline">View health details</Link>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="Health score over time" description={`${o.healthTrend.length} successful analyses`} />
          <CardBody>
            {o.healthTrend.length > 1 ? (
              <LineChart ariaLabel="Health score by analysis run" series={[{ id: "health", label: "Health score", color: "var(--s1)", points: o.healthTrend.map((t) => ({ x: Date.parse(t.at), y: t.value })) }]} bounds={[0, 100]} area height={196} />
            ) : (
              <p className="py-12 text-center text-[13px] text-muted">A trend appears after the second successful analysis.</p>
            )}
          </CardBody>
        </Card>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Lines of code" value={formatCompact(m.loc)} hint={`${formatInt(m.files)} files`} delta={delta(m.loc, p?.loc, "neutral")} />
        <MetricCard label="Avg cyclomatic complexity" value={m.avgCyclomatic === null ? <NotMeasured /> : m.avgCyclomatic.toFixed(1)} hint={m.avgCyclomatic === null ? "Python only" : undefined} delta={delta(m.avgCyclomatic, p?.avgCyclomatic, "lower", 1)} />
        <MetricCard label="Maintainability index (0–100)" value={m.maintainabilityIndex === null ? <NotMeasured /> : m.maintainabilityIndex} hint={m.maintainabilityIndex === null ? "Python only" : undefined} delta={delta(m.maintainabilityIndex, p?.maintainabilityIndex, "higher")} />
        <MetricCard label="Open issues" value={formatInt(m.openIssues)} delta={delta(m.openIssues, p?.openIssues, "lower")} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader title="Issues by severity" actions={<Link to="/health" className="text-[13px] text-accent-strong hover:underline">View all</Link>} />
          <CardBody>
            <StackedBar
              ariaLabel="Issues by severity"
              segments={(Object.keys(SEVERITY_COLOR) as Severity[]).map((s) => ({ id: s, label: SEVERITY_LABEL[s], value: o.issuesBySeverity[s], color: SEVERITY_COLOR[s], valueLabel: String(o.issuesBySeverity[s]) }))}
            />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Languages" description="Share of analysed lines" />
          <CardBody>
            <StackedBar ariaLabel="Languages by lines of code" segments={o.languages.map((l, i) => ({ id: l.language, label: l.language, value: l.loc, color: SERIES[i] ?? "var(--axis)", valueLabel: formatCompact(l.loc) }))} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Structure" />
          <CardBody className="space-y-3 text-[13px]">
            <Link to="/dependencies" className="flex items-center justify-between rounded-md px-2 py-1.5 hover:bg-hover">
              <span className="text-muted">Circular dependency groups</span>
              {m.circularDependencies === null ? <NotMeasured /> : <Badge tone={m.circularDependencies ? "serious" : "good"}>{m.circularDependencies}</Badge>}
            </Link>
            <Link to="/architecture" className="flex items-center justify-between rounded-md px-2 py-1.5 hover:bg-hover">
              <span className="text-muted">Architecture violations</span>
              {m.architectureViolations === null ? <NotMeasured /> : <Badge tone={m.architectureViolations ? "serious" : "good"}>{m.architectureViolations}</Badge>}
            </Link>
            <Link to="/complexity" className="flex items-center justify-between rounded-md px-2 py-1.5 hover:bg-hover">
              <span className="text-muted">Explore complexity by file</span>
              <span aria-hidden className="text-subtle">→</span>
            </Link>
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader title="Hotspots" description="Files that change often and are complex: the best place to refactor first." actions={<Link to="/complexity" className="text-[13px] text-accent-strong hover:underline">Open explorer</Link>} />
        {o.hotspots === null ? (
          <p className="px-4 py-8 text-center text-[13px] text-muted">Hotspots combine complexity with git history, which this version does not collect. Complexity by file is available in the <Link to="/complexity" className="text-accent-strong hover:underline">explorer</Link>.</p>
        ) : (
          <DataTable columns={hotspotColumns} rows={o.hotspots} rowKey={(h) => h.path} caption="Top hotspot files" defaultSort={{ columnId: "score", direction: "desc" }} />
        )}
      </Card>
      <LimitationsNote items={o.limitations} />
    </div>
  );
}
