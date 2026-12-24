import { useMemo, useState } from "react";
import { SearchX } from "lucide-react";
import type { ClassComplexity, ComplexityReport, FileComplexity, FunctionComplexity } from "@/domain/types";
import { RepoData } from "@/app/RepoData";
import { BarChart } from "@/shared/charts/BarChart";
import { ScatterChart } from "@/shared/charts/ScatterChart";
import { formatInt, formatRelative } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/Badge";
import { LimitationsNote } from "@/shared/ui/AnalysisNotices";
import { Button } from "@/shared/ui/Button";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { type Column, DataTable } from "@/shared/ui/DataTable";
import { SearchInput, Select, Switch } from "@/shared/ui/fields";
import { MetricCard } from "@/shared/ui/MetricCard";
import { Modal } from "@/shared/ui/Modal";
import { PageHeader } from "@/shared/ui/PageHeader";
import { DashboardSkeleton, EmptyState } from "@/shared/ui/states";

export function ComplexityPage() {
  return (
    <RepoData load={(s, r, signal) => s.getComplexity(r.id, { signal })} skeleton={<><PageHeader title="Complexity" /><DashboardSkeleton /></>}>
      {(c, repo) => (
        <>
          <PageHeader title="Complexity" description={<>Cyclomatic and cognitive complexity in <span className="text-fg">{repo.name}</span>, from the analysis {formatRelative(c.analyzedAt)}.</>} />
          <ComplexityBody c={c} />
        </>
      )}
    </RepoData>
  );
}

function ComplexityBody({ c }: { c: ComplexityReport }) {
  const [query, setQuery] = useState("");
  const [module, setModule] = useState("all");
  const [onlyOver, setOnlyOver] = useState(false);
  const [open, setOpen] = useState<FileComplexity | null>(null);
  const modules = useMemo(() => Array.from(new Set(c.files.map((f) => f.module))).sort(), [c.files]);
  const s = c.summary;

  const rows = useMemo(
    () => c.files.filter((f) => (module === "all" || f.module === module) && (!onlyOver || f.cyclomaticMax > c.threshold) && (!query.trim() || f.path.toLowerCase().includes(query.trim().toLowerCase()))),
    [c.files, c.threshold, module, onlyOver, query],
  );

  const columns: Column<FileComplexity>[] = [
    { id: "path", header: "File", sortValue: (f) => f.path, cell: (f) => <code className="bg-transparent p-0 text-xs break-all text-fg">{f.path}</code> },
    { id: "module", header: "Module", hideBelow: "lg", sortValue: (f) => f.module, cell: (f) => <span className="text-muted">{f.module}</span> },
    { id: "loc", header: "Lines", align: "right", hideBelow: "sm", sortValue: (f) => f.loc, cell: (f) => formatInt(f.loc) },
    { id: "fn", header: "Functions", align: "right", hideBelow: "lg", sortValue: (f) => f.functionCount, cell: (f) => f.functionCount },
    { id: "max", header: "Max", align: "right", sortValue: (f) => f.cyclomaticMax, cell: (f) => <CycBadge value={f.cyclomaticMax} threshold={c.threshold} /> },
    { id: "avg", header: "Avg", align: "right", hideBelow: "md", sortValue: (f) => f.cyclomaticAvg, cell: (f) => f.cyclomaticAvg.toFixed(1) },
    { id: "mi", header: "Maintainability", align: "right", hideBelow: "md", sortValue: (f) => f.maintainabilityIndex ?? -1, cell: (f) => (f.maintainabilityIndex === null ? "—" : `${f.maintainabilityIndex.toFixed(1)}${f.maintainabilityRank ? ` (${f.maintainabilityRank})` : ""}`) },
    ...(c.files.some((f) => f.commits90d !== null)
      ? [{ id: "churn", header: "Commits (90d)", align: "right" as const, hideBelow: "lg" as const, sortValue: (f: FileComplexity) => f.commits90d ?? -1, cell: (f: FileComplexity) => f.commits90d ?? "—" }]
      : []),
  ];

  const classColumns: Column<ClassComplexity>[] = [
    { id: "name", header: "Class", sortValue: (k) => k.name, cell: (k) => <code className="bg-transparent p-0 text-fg">{k.name}</code> },
    { id: "path", header: "File", hideBelow: "md", sortValue: (k) => k.path, cell: (k) => <code className="bg-transparent p-0 text-xs break-all">{k.path}:{k.line}</code> },
    { id: "methods", header: "Methods", align: "right", sortValue: (k) => k.methods, cell: (k) => k.methods },
    { id: "loc", header: "Lines", align: "right", hideBelow: "sm", sortValue: (k) => k.loc, cell: (k) => formatInt(k.loc) },
    { id: "cc", header: "Cyclomatic", align: "right", sortValue: (k) => k.cyclomatic, cell: (k) => k.cyclomatic },
  ];

  const fnColumns: Column<FunctionComplexity>[] = [
    { id: "name", header: "Function", cell: (f) => <code className="bg-transparent p-0 text-fg">{f.name}</code>, sortValue: (f) => f.name },
    { id: "line", header: "Line", align: "right", cell: (f) => f.line, sortValue: (f) => f.line },
    { id: "cyc", header: "Cyclomatic", align: "right", cell: (f) => <span>{f.rank} · <CycBadge value={f.cyclomatic} threshold={c.threshold} /></span>, sortValue: (f) => f.cyclomatic },
    { id: "cog", header: "Cognitive", align: "right", cell: (f) => <CycBadge value={f.cognitive} threshold={c.cognitiveThreshold} />, sortValue: (f) => f.cognitive },
    { id: "nest", header: "Nesting", align: "right", cell: (f) => f.maxNesting, sortValue: (f) => f.maxNesting },
    { id: "params", header: "Params", align: "right", cell: (f) => f.params, sortValue: (f) => f.params },
    { id: "loc", header: "Lines", align: "right", cell: (f) => f.loc, sortValue: (f) => f.loc },
  ];

  return (
    <div className="space-y-4">
      <LimitationsNote items={c.limitations} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Average cyclomatic" value={s.avgCyclomatic.toFixed(1)} hint={`Cognitive avg ${s.avgCognitive.toFixed(1)}`} />
        <MetricCard label="90th percentile" value={s.p90Cyclomatic} hint="9 in 10 functions are at or below" />
        <MetricCard label="Highest function" value={s.maxCyclomatic} hint={`Threshold is ${c.threshold}`} />
        <MetricCard label="Over threshold" value={s.functionsOverThreshold} hint={`of ${formatInt(s.totalFunctions)} functions`} />
      </div>

      <div className="grid gap-4 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <CardHeader title="Distribution" description={`Functions by cyclomatic complexity. Orange ranges start above the threshold of ${c.threshold}.`} />
          <CardBody><BarChart ariaLabel="Number of functions in each cyclomatic complexity range" data={c.distribution.map((b) => ({ label: b.label, value: b.count, color: b.min > c.threshold ? "var(--s2)" : "var(--s1)", detail: b.min > c.threshold ? "functions over threshold" : "functions" }))} height={260} /></CardBody>
        </Card>
        <Card className="lg:col-span-3">
          <CardHeader title="Size vs complexity" description="Each mark is a file. Diamonds have a function over the threshold; select one to inspect it." />
          <CardBody>
            <ScatterChart
              ariaLabel="Files plotted by lines of code and maximum cyclomatic complexity"
              xLabel="Lines"
              yLabel="Max complexity"
              height={260}
              threshold={{ value: c.threshold, label: `threshold ${c.threshold}` }}
              points={c.files.map((f) => ({ id: f.path, x: f.loc, y: f.cyclomaticMax, label: f.path, flagged: f.cyclomaticMax > c.threshold }))}
              selectedId={open?.path ?? null}
              onSelect={(id) => setOpen(c.files.find((f) => f.path === id) ?? null)}
            />
          </CardBody>
        </Card>
      </div>

      <Card aria-labelledby="files-heading">
        <CardHeader id="files-heading" title="Files" description={c.truncated ? `Sorted by highest function complexity. Showing ${c.files.length} of ${formatInt(c.filesTotal)} files. Select a row for its functions.` : "Sorted by highest function complexity. Select a row for its functions."} />
        <div className="flex flex-wrap items-center gap-3 border-b border-line p-3">
          <SearchInput value={query} onChange={setQuery} placeholder="Filter by path" label="Filter files" className="w-full sm:w-64" />
          <Select aria-label="Filter by module" value={module} onChange={(e) => setModule(e.target.value)} className="w-full sm:w-44">
            <option value="all">All modules</option>
            {modules.map((m) => <option key={m} value={m}>{m}</option>)}
          </Select>
          <div className="w-full sm:w-auto"><Switch checked={onlyOver} onChange={setOnlyOver} label="Only over threshold" /></div>
          <p className="tnum text-xs text-muted sm:ml-auto" aria-live="polite">{rows.length} of {c.files.length} files</p>
        </div>
        <DataTable
          columns={columns}
          rows={rows}
          rowKey={(f) => f.path}
          caption="Files by complexity"
          defaultSort={{ columnId: "max", direction: "desc" }}
          pageSize={12}
          onRowActivate={setOpen}
          selectedKey={open?.path ?? null}
          empty={<EmptyState icon={<SearchX />} title="No files match" description="Change the module, path or threshold filters." action={<Button onClick={() => (setQuery(""), setModule("all"), setOnlyOver(false))}>Clear filters</Button>} />}
        />
      </Card>

      {c.classes.length ? (
        <Card aria-labelledby="classes-heading">
          <CardHeader id="classes-heading" title="Classes" description="Cyclomatic complexity of a class is 1 plus the decision points in its methods (Radon)." />
          <DataTable columns={classColumns} rows={c.classes} rowKey={(k) => `${k.path}:${k.line}`} caption="Classes by complexity" defaultSort={{ columnId: "cc", direction: "desc" }} pageSize={8} />
        </Card>
      ) : null}

      <Modal open={open !== null} onClose={() => setOpen(null)} variant="drawer" title={open ? open.path.split("/").pop() ?? open.path : "File"} description={open ? <code className="bg-transparent p-0 break-all">{open.path}</code> : undefined}>
        {open ? (
          <div className="space-y-5">
            <dl className="grid grid-cols-2 gap-3 text-[13px]">
              {([["Lines", formatInt(open.loc)], ["Functions", open.functionCount], ["Max complexity", open.cyclomaticMax], ["Maintainability", open.maintainabilityIndex === null ? "—" : open.maintainabilityIndex.toFixed(1)], ["Cognitive total", open.cognitiveTotal], ["Average complexity", open.cyclomaticAvg.toFixed(1)]] as const).map(([k, v]) => (
                <div key={k} className="rounded-md border border-line p-2.5"><dt className="text-xs text-muted">{k}</dt><dd className="tnum mt-0.5 text-[15px] font-semibold text-fg">{v}</dd></div>
              ))}
            </dl>
            <div className="-mx-5 border-t border-line pt-1">
              <DataTable columns={fnColumns} rows={open.functions} rowKey={(f) => `${f.name}:${f.line}`} caption={`Functions in ${open.path}`} defaultSort={{ columnId: "cyc", direction: "desc" }} pageSize={8} />
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}

function CycBadge({ value, threshold }: { value: number; threshold: number }) {
  return value > threshold ? <Badge tone={value > threshold * 2 ? "critical" : "serious"}>{value}<span className="sr-only"> (over threshold)</span></Badge> : <span>{value}</span>;
}
