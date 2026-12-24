import { useMemo, useState } from "react";
import { Copy, Lightbulb, SearchX } from "lucide-react";
import type { CodeHealthReport, HealthIssue, Severity } from "@/domain/types";
import { RepoData } from "@/app/RepoData";
import { RunAnalysisButton } from "@/features/analysis/RunAnalysisButton";
import { LineChart } from "@/shared/charts/LineChart";
import { ScoreRing } from "@/shared/charts/ScoreRing";
import { toneColor } from "@/shared/charts/utils";
import { formatRelative, scoreTone } from "@/shared/lib/format";
import { SeverityBadge, severityLabel } from "@/shared/ui/Badge";
import { Button } from "@/shared/ui/Button";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { type Column, DataTable } from "@/shared/ui/DataTable";
import { SearchInput, Select } from "@/shared/ui/fields";
import { IncompleteAnalysisBanner, LimitationsNote, NotMeasured, ToolStatusList } from "@/shared/ui/AnalysisNotices";
import { Modal } from "@/shared/ui/Modal";
import { PageHeader } from "@/shared/ui/PageHeader";
import { DashboardSkeleton, EmptyState } from "@/shared/ui/states";
import { useToast } from "@/shared/ui/Toast";

const SEVERITIES: Severity[] = ["critical", "serious", "warning", "info"];

export function HealthPage() {
  return (
    <RepoData load={(s, r, signal) => s.getHealth(r.id, { signal })} skeleton={<><PageHeader title="Code health" /><DashboardSkeleton cards={0} /></>}>
      {(h, repo) => (
        <>
          <PageHeader title="Code health" description={<>Weighted score for <span className="text-fg">{repo.name}</span>, from the analysis {formatRelative(h.analyzedAt)}.</>} actions={<RunAnalysisButton variant="secondary" label="Re-run analysis" />} />
          <HealthBody h={h} />
        </>
      )}
    </RepoData>
  );
}

function HealthBody({ h }: { h: CodeHealthReport }) {
  const [query, setQuery] = useState("");
  const [severity, setSeverity] = useState<Severity | "all">("all");
  const [category, setCategory] = useState("all");
  const [open, setOpen] = useState<HealthIssue | null>(null);
  const { notify } = useToast();

  const rows = useMemo(
    () =>
      h.issues.filter((i) => {
        if (severity !== "all" && i.severity !== severity) return false;
        if (category !== "all" && i.categoryId !== category) return false;
        const q = query.trim().toLowerCase();
        return !q || i.path.toLowerCase().includes(q) || i.title.toLowerCase().includes(q) || i.rule.toLowerCase().includes(q);
      }),
    [h.issues, severity, category, query],
  );
  const order: Record<Severity, number> = { critical: 0, serious: 1, warning: 2, info: 3 };
  const measuredCount = h.categories.filter((c) => c.measured).length;

  const columns: Column<HealthIssue>[] = [
    { id: "severity", header: "Severity", sortValue: (i) => 3 - order[i.severity], cell: (i) => <SeverityBadge severity={i.severity} /> },
    { id: "title", header: "Issue", sortValue: (i) => i.title, cell: (i) => (<div className="min-w-0"><p className="truncate text-fg">{i.title}</p><p className="truncate font-mono text-xs text-muted">{i.rule}</p></div>) },
    { id: "path", header: "Location", hideBelow: "md", sortValue: (i) => i.path, cell: (i) => <code className="bg-transparent p-0 text-xs break-all">{i.path}{i.line ? `:${i.line}` : ""}</code> },
    { id: "tool", header: "Source", hideBelow: "lg", sortValue: (i) => i.tool, cell: (i) => <span className="text-muted">{i.tool}</span> },
    { id: "category", header: "Category", hideBelow: "lg", sortValue: (i) => i.categoryId, cell: (i) => <span className="text-muted">{h.categories.find((c) => c.id === i.categoryId)?.label ?? i.categoryId}</span> },
  ];

  return (
    <div className="space-y-4">
      <IncompleteAnalysisBanner tools={h.toolStatuses} warnings={h.degraded ? h.warnings : []} />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="flex flex-col items-center justify-center gap-2 p-6">
          <ScoreRing score={h.score} grade={h.grade} />
          <p className="text-[13px] text-muted">Grade {h.grade}</p>
          <p className="max-w-[16rem] text-center text-xs text-muted">Based on {measuredCount} of {h.categories.length} categories{measuredCount < h.categories.length ? "; the rest could not be measured and are excluded." : "."}</p>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title="Categories" description="Each measured category is scored 0–100. Open “How it’s calculated” to see the formula and the measured inputs." />
          <ul className="divide-y divide-line">
            {h.categories.map((c) => (
              <li key={c.id} className="px-4 py-3">
                <div className="grid grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1.5 sm:grid-cols-[11rem_1fr_auto]">
                  <div>
                    <p className="text-[13px] font-medium text-fg">{c.label}</p>
                    <p className="text-xs text-muted">{c.measured ? `${Math.round(c.effectiveWeight * 100)}% of score${Math.round(c.effectiveWeight * 100) !== Math.round(c.weight * 100) ? ` (nominal ${Math.round(c.weight * 100)}%)` : ""}` : "Excluded from score"}</p>
                  </div>
                  <div className="order-3 col-span-2 sm:order-none sm:col-span-1">
                    {c.measured && c.score !== null ? (
                      <div role="img" aria-label={`${c.label} score ${c.score} out of 100`} className="h-1.5 overflow-hidden rounded-full bg-hover">
                        <div className="h-full rounded-full" style={{ width: `${c.score}%`, background: toneColor(scoreTone(c.score)) }} />
                      </div>
                    ) : null}
                    <p className="mt-1.5 text-xs text-muted">{c.summary}</p>
                  </div>
                  <p className="tnum text-right text-[15px] font-semibold text-fg">{c.score === null ? <NotMeasured>n/a</NotMeasured> : c.score}</p>
                </div>
                <details className="mt-2 text-xs text-muted">
                  <summary className="cursor-pointer text-accent-strong">How it’s calculated</summary>
                  <p className="mt-1.5 max-w-prose">{c.formula}</p>
                  {Object.keys(c.inputs).length ? (
                    <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-0.5 font-mono">
                      {Object.entries(c.inputs).map(([k, v]) => (<div key={k} className="contents"><dt>{k}</dt><dd className="text-fg">{Array.isArray(v) ? v.join(", ") : String(v)}</dd></div>))}
                    </dl>
                  ) : null}
                </details>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {h.improvements.length ? (
        <Card aria-labelledby="improvements-heading">
          <CardHeader id="improvements-heading" title="Suggested improvements" description="Derived from the findings below, most valuable first." />
          <ol className="divide-y divide-line">
            {h.improvements.map((i) => (
              <li key={i.priority} className="flex gap-3 px-4 py-3">
                <Lightbulb aria-hidden className="mt-0.5 size-4 shrink-0 text-muted" />
                <div className="min-w-0 text-[13px]">
                  <p className="font-medium text-fg">{i.title}</p>
                  <p className="mt-0.5 text-muted">{i.detail}</p>
                  {i.locations.length ? <p className="mt-1 font-mono text-xs break-all text-muted">{i.locations.join("  ")}</p> : null}
                </div>
              </li>
            ))}
          </ol>
        </Card>
      ) : null}

      <Card>
        <CardHeader title="Score trend" description="Health score after each successful analysis" />
        <CardBody>
          {h.trend.length > 1 ? (
            <LineChart ariaLabel="Health score trend" series={[{ id: "s", label: "Health score", color: "var(--s1)", points: h.trend.map((t) => ({ x: Date.parse(t.at), y: t.value })) }]} bounds={[0, 100]} area height={180} />
          ) : (
            <p className="py-8 text-center text-[13px] text-muted">A trend appears after the second successful analysis.</p>
          )}
        </CardBody>
      </Card>

      <Card aria-labelledby="tools-heading">
        <CardHeader id="tools-heading" title="Analysis tools" description="Every analyzer reports whether it actually ran." />
        <ToolStatusList tools={h.toolStatuses.length ? h.toolStatuses : []} />
        {h.toolStatuses.length === 0 ? <p className="px-4 pb-4 text-[13px] text-muted">No tool information was recorded for this analysis.</p> : null}
      </Card>

      <Card aria-labelledby="issues-heading">
        <CardHeader id="issues-heading" title="Issues" description={h.issuesTruncated ? `Showing the ${h.issues.length} most severe of ${h.issuesTotal} findings. Select a row for details.` : "Select a row for details."} />
        <div className="flex flex-wrap items-center gap-3 border-b border-line p-3">
          <SearchInput value={query} onChange={setQuery} placeholder="File, rule or title" label="Search issues" className="w-full sm:w-64" />
          <Select aria-label="Filter by severity" value={severity} onChange={(e) => setSeverity(e.target.value as Severity | "all")} className="w-full sm:w-40">
            <option value="all">All severities</option>
            {SEVERITIES.map((s) => <option key={s} value={s}>{severityLabel(s)}</option>)}
          </Select>
          <Select aria-label="Filter by category" value={category} onChange={(e) => setCategory(e.target.value)} className="w-full sm:w-44">
            <option value="all">All categories</option>
            {h.categories.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
          </Select>
          <p className="tnum text-xs text-muted sm:ml-auto" aria-live="polite">{rows.length} of {h.issues.length} issues</p>
        </div>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(i) => i.id}
          caption="Code health issues"
          defaultSort={{ columnId: "severity", direction: "desc" }}
          pageSize={12}
          onRowActivate={setOpen}
          selectedKey={open?.id ?? null}
          empty={<EmptyState icon={<SearchX />} title={h.issues.length ? "No issues match" : "No issues found"} description={h.issues.length ? "Adjust the filters to see more." : "The analysis didn't flag anything."} action={h.issues.length ? <Button onClick={() => (setQuery(""), setSeverity("all"), setCategory("all"))}>Clear filters</Button> : undefined} />}
        />
      </Card>

      <Modal
        open={open !== null}
        onClose={() => setOpen(null)}
        variant="drawer"
        title={open?.title ?? "Issue"}
        description={open ? <SeverityBadge severity={open.severity} /> : undefined}
        footer={open ? <Button icon={<Copy aria-hidden className="size-3.5" />} onClick={() => void navigator.clipboard?.writeText(`${open.path}${open.line ? `:${open.line}` : ""}`).then(() => notify("Location copied."), () => notify("Couldn't copy to the clipboard.", "error"))}>Copy location</Button> : undefined}
      >
        {open ? (
          <dl className="space-y-4 text-[13px]">
            <div><dt className="text-xs text-muted">What was found</dt><dd className="mt-1 text-fg">{open.message.split(/(`[^`]+`)/g).map((p, i) => (p.startsWith("`") ? <code key={i}>{p.slice(1, -1)}</code> : p))}</dd></div>
            <div><dt className="text-xs text-muted">Location</dt><dd className="mt-1"><code className="break-all">{open.path}{open.line ? `:${open.line}` : ""}</code></dd></div>
            <div><dt className="text-xs text-muted">Rule</dt><dd className="mt-1"><code>{open.rule}</code></dd></div>
            <div><dt className="text-xs text-muted">Category</dt><dd className="mt-1 text-fg">{h.categories.find((c) => c.id === open.categoryId)?.label ?? open.categoryId}</dd></div>
            <div><dt className="text-xs text-muted">Detected by</dt><dd className="mt-1"><code>{open.tool}</code></dd></div>
            {open.suggestion ? <div><dt className="text-xs text-muted">Suggested improvement</dt><dd className="mt-1 text-fg">{open.suggestion}</dd></div> : null}
            <DuplicateLocations data={open.data} />
          </dl>
        ) : null}
      </Modal>
      <LimitationsNote items={h.limitations} />
      {h.skippedTotal ? (
        <details className="rounded-lg border border-line bg-surface p-3 text-[13px] text-muted">
          <summary className="cursor-pointer text-fg">{h.skippedTotal} file{h.skippedTotal === 1 ? " was" : "s were"} skipped</summary>
          <ul className="mt-2 space-y-0.5 font-mono text-xs">{h.skippedFiles.map((f) => <li key={f.path}>{f.path} — {f.reason}</li>)}</ul>
        </details>
      ) : null}
    </div>
  );
}

interface DuplicateLocation { path: string; start_line: number; end_line: number }

/** For duplicate findings: every location, plus the textual-vs-semantic caveat. */
function DuplicateLocations({ data }: { data: Record<string, unknown> }) {
  const locations = data.locations as DuplicateLocation[] | undefined;
  if (!Array.isArray(locations)) return null;
  return (
    <>
      <div>
        <dt className="text-xs text-muted">All locations ({locations.length})</dt>
        <dd className="mt-1 space-y-1">{locations.map((l) => <code key={`${l.path}:${l.start_line}`} className="block break-all">{l.path}:{l.start_line}–{l.end_line}</code>)}</dd>
      </div>
      <div>
        <dt className="text-xs text-muted">Match type</dt>
        <dd className="mt-1 text-fg">{data.match_kind === "normalized_tokens" ? "Same token structure after ignoring names and literals" : "Identical text after ignoring whitespace and comments"}. Semantic equivalence: not assessed.</dd>
      </div>
    </>
  );
}
