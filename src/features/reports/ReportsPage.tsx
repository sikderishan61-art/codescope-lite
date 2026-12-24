import { useMemo, useState } from "react";
import { Download, FileText, Loader2, Plus } from "lucide-react";
import type { NewReportInput, ReportFormat, ReportKind, ReportSummary } from "@/domain/types";
import { RepoGate } from "@/app/RepoData";
import { useData } from "@/data/DataProvider";
import { usePolling } from "@/shared/hooks/useMisc";
import { useResource } from "@/shared/hooks/useResource";
import { describeError } from "@/shared/lib/errors";
import { saveBlob } from "@/shared/lib/download";
import { formatBytes, formatDateTime } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/Badge";
import { Button } from "@/shared/ui/Button";
import { Card } from "@/shared/ui/Card";
import { type Column, DataTable } from "@/shared/ui/DataTable";
import { Field, SearchInput, Segmented, Select } from "@/shared/ui/fields";
import { Modal } from "@/shared/ui/Modal";
import { PageHeader } from "@/shared/ui/PageHeader";
import { EmptyState, ErrorState, LoadingBlock } from "@/shared/ui/states";
import { useToast } from "@/shared/ui/Toast";
import type { Repository } from "@/domain/types";

const KINDS: Record<ReportKind, { label: string; description: string }> = {
  executive: { label: "Executive summary", description: "Headline metrics for a status update." },
  health: { label: "Code health issues", description: "Every issue with severity, rule and location." },
  complexity: { label: "Complexity by file", description: "Per-file complexity and maintainability." },
  dependencies: { label: "Dependency edges", description: "Which module imports which, with counts." },
};
const FORMATS: Array<{ value: ReportFormat; label: string }> = [
  { value: "markdown", label: "Markdown" },
  { value: "csv", label: "CSV" },
  { value: "json", label: "JSON" },
];

export function ReportsPage() {
  return (
    <RepoGate skeleton={<><PageHeader title="Reports" /><LoadingBlock rows={4} /></>}>{(repo) => <ReportsBody key={repo.id} repo={repo} />}</RepoGate>
  );
}

function ReportsBody({ repo }: { repo: Repository }) {
  const { source } = useData();
  const { notify } = useToast();
  const reports = useResource((signal) => source.listReports(repo.id, { signal }), [source, repo.id]);
  const [creating, setCreating] = useState(false);
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<ReportKind | "all">("all");
  const [downloading, setDownloading] = useState<string | null>(null);
  const generating = reports.status === "success" && reports.data.some((r) => r.status === "generating");
  usePolling(reports.reload, 1200, generating);

  const rows = useMemo(
    () => (reports.status === "success" ? reports.data.filter((r) => (kind === "all" || r.kind === kind) && r.title.toLowerCase().includes(query.trim().toLowerCase())) : []),
    [reports, kind, query],
  );

  const download = async (r: ReportSummary) => {
    setDownloading(r.id);
    try {
      const { filename, blob } = await source.downloadReport(r);
      saveBlob(filename, blob);
      notify(`Downloaded ${filename}.`);
    } catch (e) {
      notify(`${describeError(e).title}. ${describeError(e).message}`, "error");
    } finally {
      setDownloading(null);
    }
  };

  const columns: Column<ReportSummary>[] = [
    { id: "title", header: "Report", sortValue: (r) => r.title, cell: (r) => <span className="font-medium text-fg">{r.title}</span> },
    { id: "format", header: "Format", hideBelow: "sm", cell: (r) => <Badge>{r.format.toUpperCase()}</Badge> },
    { id: "created", header: "Created", sortValue: (r) => Date.parse(r.createdAt), cell: (r) => <span className="whitespace-nowrap text-muted">{formatDateTime(r.createdAt)}</span> },
    { id: "size", header: "Size", align: "right", hideBelow: "md", sortValue: (r) => r.sizeBytes, cell: (r) => formatBytes(r.sizeBytes) },
    { id: "status", header: "Status", cell: (r) => (r.status === "generating" ? <Badge tone="accent" icon={<Loader2 aria-hidden className="size-3 animate-spin" />}>Generating</Badge> : r.status === "failed" ? <Badge tone="critical">Failed</Badge> : <Badge tone="good">Ready</Badge>) },
    {
      id: "actions",
      header: "Download",
      align: "right",
      cell: (r) => (
        <Button size="sm" icon={<Download aria-hidden className="size-3.5" />} disabled={r.status !== "ready"} loading={downloading === r.id} onClick={() => void download(r)} aria-label={`Download ${r.title} as ${r.format}`}>
          <span className="hidden sm:inline">Download</span>
        </Button>
      ),
    },
  ];

  const canCreate = repo.latestRunId !== null;
  return (
    <>
      <PageHeader
        title="Reports"
        description={`Exports of analysis results for ${repo.name}.`}
        actions={<Button variant="primary" icon={<Plus aria-hidden className="size-3.5" />} disabled={!canCreate} onClick={() => setCreating(true)}>Generate report</Button>}
      />
      {!canCreate ? <p className="mb-4 text-[13px] text-muted">Reports need a completed analysis. Run one from the Analysis page first.</p> : null}
      <Card>
        {reports.status === "loading" ? (
          <div className="p-4"><LoadingBlock label="Loading reports" rows={3} /></div>
        ) : reports.status === "error" ? (
          <ErrorState error={reports.error} onRetry={reports.reload} />
        ) : reports.data.length === 0 ? (
          <EmptyState icon={<FileText />} title="No reports yet" description="Generate a report to export results as Markdown, CSV or JSON." action={canCreate ? <Button variant="primary" icon={<Plus aria-hidden className="size-3.5" />} onClick={() => setCreating(true)}>Generate report</Button> : undefined} />
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-3 border-b border-line p-3">
              <SearchInput value={query} onChange={setQuery} placeholder="Report title" label="Search reports" className="w-full sm:w-64" />
              <Select aria-label="Filter by type" value={kind} onChange={(e) => setKind(e.target.value as ReportKind | "all")} className="w-full sm:w-48">
                <option value="all">All types</option>
                {(Object.keys(KINDS) as ReportKind[]).map((k) => <option key={k} value={k}>{KINDS[k].label}</option>)}
              </Select>
            </div>
            <DataTable columns={columns} rows={rows} rowKey={(r) => r.id} caption="Reports" defaultSort={{ columnId: "created", direction: "desc" }} empty={<EmptyState icon={<FileText />} title="No reports match" description="Change the search or type filter." />} />
          </>
        )}
      </Card>
      <GenerateModal open={creating} onClose={() => setCreating(false)} repo={repo} onCreated={reports.reload} />
    </>
  );
}

function GenerateModal({ open, onClose, repo, onCreated }: { open: boolean; onClose: () => void; repo: Repository; onCreated: () => void }) {
  const { source } = useData();
  const { notify } = useToast();
  const runs = useResource((signal) => source.listRuns(repo.id, { signal }), [source, repo.id, open]);
  const [kind, setKind] = useState<ReportKind>("executive");
  const [format, setFormat] = useState<ReportFormat>("markdown");
  const [runId, setRunId] = useState("");
  const [busy, setBusy] = useState(false);
  const succeeded = runs.status === "success" ? runs.data.filter((r) => r.status === "succeeded") : [];
  const chosen = runId || succeeded[0]?.id || repo.latestRunId || "";

  const submit = async () => {
    setBusy(true);
    const input: NewReportInput = { kind, format, runId: chosen };
    try {
      await source.createReport(repo.id, input);
      notify(`Generating ${KINDS[kind].label.toLowerCase()}…`);
      onCreated();
      onClose();
    } catch (e) {
      notify(`${describeError(e).title}. ${describeError(e).message}`, "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title="Generate report" description="Choose what to export. Reports use the results of one analysis run." footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" loading={busy} disabled={!chosen} onClick={() => void submit()}>Generate report</Button></>}>
      <div className="space-y-5">
        <fieldset>
          <legend className="mb-2 text-[13px] font-medium text-fg">Report type</legend>
          <div className="space-y-2">
            {(Object.keys(KINDS) as ReportKind[]).map((k) => (
              <label key={k} className="flex cursor-pointer items-start gap-3 rounded-md border border-line p-3 has-[:checked]:border-accent has-[:checked]:bg-accent-soft has-[:focus-visible]:outline-2">
                <input type="radio" name="report-kind" value={k} checked={kind === k} onChange={() => setKind(k)} className="mt-0.5 accent-[var(--accent)]" />
                <span><span className="block text-[13px] font-medium text-fg">{KINDS[k].label}</span><span className="block text-xs text-muted">{KINDS[k].description}</span></span>
              </label>
            ))}
          </div>
        </fieldset>
        <div>
          <p className="mb-2 text-[13px] font-medium text-fg" id="fmt-label">Format</p>
          <Segmented label="Format" value={format} onChange={setFormat} options={FORMATS} />
        </div>
        <Field label="Analysis run" hint="Defaults to the latest successful run.">
          {(a) => (
            <Select {...{ id: a.id }} value={chosen} onChange={(e) => setRunId(e.target.value)} disabled={runs.status !== "success"}>
              {succeeded.map((r) => <option key={r.id} value={r.id}>{r.id.replace(/^run_/, "")} · {formatDateTime(r.startedAt)}</option>)}
              {succeeded.length === 0 && chosen ? <option value={chosen}>{chosen.replace(/^run_/, "")}</option> : null}
            </Select>
          )}
        </Field>
      </div>
    </Modal>
  );
}
