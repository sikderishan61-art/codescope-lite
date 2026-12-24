import { useMemo, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { ExternalLink, FolderGit2, FolderPlus, Play, Plus, Trash2 } from "lucide-react";
import type { Repository } from "@/domain/types";
import { useData } from "@/data/DataProvider";
import { useRepositories } from "@/data/RepositoryContext";
import { useStartAnalysis } from "@/features/analysis/useStartAnalysis";
import { describeError } from "@/shared/lib/errors";
import { formatCompact, formatRelative, scoreTone } from "@/shared/lib/format";
import { Badge, type BadgeTone } from "@/shared/ui/Badge";
import { Button } from "@/shared/ui/Button";
import { Card } from "@/shared/ui/Card";
import { type Column, DataTable } from "@/shared/ui/DataTable";
import { Field, Segmented, SearchInput, TextInput } from "@/shared/ui/fields";
import { ConfirmDialog, Modal } from "@/shared/ui/Modal";
import { PageHeader } from "@/shared/ui/PageHeader";
import { EmptyState, ErrorState, LoadingBlock } from "@/shared/ui/states";
import { useToast } from "@/shared/ui/Toast";

type StatusFilter = "all" | "analyzed" | "pending" | "failed";
const FILTERS = [
  { value: "all", label: "All" },
  { value: "analyzed", label: "Analyzed" },
  { value: "pending", label: "Not analyzed" },
  { value: "failed", label: "Failed" },
] as const;

const STATUS: Record<Repository["status"], { tone: BadgeTone; label: string }> = {
  analyzed: { tone: "good", label: "Analyzed" },
  analyzing: { tone: "accent", label: "Analyzing" },
  never_analyzed: { tone: "neutral", label: "Not analyzed" },
  failed: { tone: "critical", label: "Failed" },
};

export function RepositoriesPage() {
  const { list, repositories, selected, select, reload } = useRepositories();
  const { source } = useData();
  const { notify } = useToast();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { start } = useStartAnalysis();
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<StatusFilter>("all");
  const [toRemove, setToRemove] = useState<Repository | null>(null);
  const [removing, setRemoving] = useState(false);
  const adding = params.get("add") === "1";

  const setAdding = (open: boolean) =>
    setParams((p) => {
      const next = new URLSearchParams(p);
      if (open) next.set("add", "1");
      else next.delete("add");
      return next;
    }, { replace: true });

  const rows = useMemo(
    () =>
      repositories.filter((r) => {
        if (query && !r.name.toLowerCase().includes(query.toLowerCase())) return false;
        if (filter === "analyzed") return r.status === "analyzed";
        if (filter === "pending") return r.status === "never_analyzed" || r.status === "analyzing";
        if (filter === "failed") return r.status === "failed";
        return true;
      }),
    [repositories, query, filter],
  );

  const columns: Column<Repository>[] = [
    {
      id: "name",
      header: "Repository",
      sortValue: (r) => r.name,
      cell: (r) => (
        <div className="min-w-0">
          <button type="button" onClick={() => (select(r.id), navigate("/"))} className="block max-w-full truncate rounded font-medium text-fg hover:underline">
            {r.name}
          </button>
          {/^https?:\/\//.test(r.url) ? (
            <a href={r.url} target="_blank" rel="noreferrer" className="mt-0.5 inline-flex max-w-full items-center gap-1 truncate text-xs text-muted hover:text-fg">
              <span className="truncate">{r.url.replace(/^https?:\/\//, "")}</span>
              <ExternalLink aria-hidden className="size-3 shrink-0" />
              <span className="sr-only">(opens in a new tab)</span>
            </a>
          ) : (
            <p className="mt-0.5 max-w-full truncate font-mono text-xs text-muted" title={r.url}>{r.url.startsWith("upload:") ? "Uploaded archive" : r.url}</p>
          )}
        </div>
      ),
    },
    { id: "status", header: "Status", sortValue: (r) => r.status, cell: (r) => <Badge tone={STATUS[r.status].tone}>{STATUS[r.status].label}</Badge> },
    { id: "lang", header: "Language", hideBelow: "md", sortValue: (r) => r.primaryLanguage, cell: (r) => r.primaryLanguage ?? <span className="text-subtle">—</span> },
    { id: "loc", header: "Lines", align: "right", hideBelow: "lg", sortValue: (r) => r.loc, cell: (r) => (r.loc ? formatCompact(r.loc) : <span className="text-subtle">—</span>) },
    {
      id: "health",
      header: "Health",
      align: "right",
      hideBelow: "sm",
      sortValue: (r) => r.healthScore,
      cell: (r) => (r.healthScore === null ? <span className="text-subtle">—</span> : <Badge tone={scoreTone(r.healthScore)}>{r.healthScore}</Badge>),
    },
    { id: "last", header: "Last analyzed", hideBelow: "md", sortValue: (r) => (r.lastAnalyzedAt ? Date.parse(r.lastAnalyzedAt) : null), cell: (r) => <span className="text-muted">{formatRelative(r.lastAnalyzedAt)}</span> },
    {
      id: "actions",
      header: "Actions",
      align: "right",
      cell: (r) => (
        <div className="flex justify-end gap-1">
          <Button size="sm" variant="ghost" icon={<Play aria-hidden className="size-3.5" />} disabled={r.status === "analyzing"} onClick={() => void start(r)} aria-label={`Analyze ${r.name}`}>
            <span className="hidden sm:inline">Analyze</span>
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setToRemove(r)} aria-label={`Remove ${r.name}`} className="hover:text-critical-text">
            <Trash2 aria-hidden className="size-3.5" />
          </Button>
        </div>
      ),
    },
  ];

  const confirmRemove = async () => {
    if (!toRemove) return;
    setRemoving(true);
    try {
      await source.removeRepository(toRemove.id);
      notify(`Removed ${toRemove.name}.`);
      setToRemove(null);
      reload();
    } catch (error) {
      notify(`${describeError(error).title}. ${describeError(error).message}`, "error");
    } finally {
      setRemoving(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Repositories"
        description="Repositories CodeScope can analyse. Select one in the header to scope every analysis page to it."
        actions={
          <Button variant="primary" icon={<Plus aria-hidden className="size-3.5" />} onClick={() => setAdding(true)}>
            Add repository
          </Button>
        }
      />
      <Card>
        {list.status === "loading" ? (
          <div className="p-4"><LoadingBlock label="Loading repositories" rows={4} /></div>
        ) : list.status === "error" ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : repositories.length === 0 ? (
          <EmptyState icon={<FolderPlus />} title="No repositories yet" description="Add a repository URL to start analysing its code quality, complexity and dependencies." action={<Button variant="primary" icon={<Plus aria-hidden className="size-3.5" />} onClick={() => setAdding(true)}>Add repository</Button>} />
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-3 border-b border-line p-3">
              <SearchInput value={query} onChange={setQuery} placeholder="Filter by name" label="Filter repositories" className="w-full sm:w-64" />
              <Segmented label="Filter by status" value={filter} onChange={setFilter} options={FILTERS} />
              <p className="tnum ml-auto text-xs text-muted" aria-live="polite">{rows.length} of {repositories.length}</p>
            </div>
            <DataTable
              columns={columns}
              rows={rows}
              rowKey={(r) => r.id}
              caption="Repositories"
              defaultSort={{ columnId: "name", direction: "asc" }}
              selectedKey={selected?.id ?? null}
              empty={<EmptyState icon={<FolderGit2 />} title="No repositories match" description="Try a different name or status filter." action={<Button onClick={() => (setQuery(""), setFilter("all"))}>Clear filters</Button>} />}
            />
          </>
        )}
      </Card>

      <AddRepositoryModal open={adding} onClose={() => setAdding(false)} />
      <ConfirmDialog
        open={toRemove !== null}
        onClose={() => setToRemove(null)}
        onConfirm={() => void confirmRemove()}
        loading={removing}
        title={`Remove ${toRemove?.name ?? "repository"}?`}
        description="Its analysis history and reports are deleted from CodeScope. The repository itself is not touched."
        confirmLabel="Remove repository"
      />
    </>
  );
}

const URL_PATTERN = /^https?:\/\/[^/\s]+\/[^/\s]+\/[^/\s#?]+\/?$/;

type AddVia = "path" | "archive";

function AddRepositoryModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { source } = useData();
  const { reload, select } = useRepositories();
  const { notify } = useToast();
  const realApi = source.mode === "api";
  const [via, setVia] = useState<AddVia>("path");
  const [url, setUrl] = useState("");
  const [branch, setBranch] = useState("main");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const close = () => {
    setUrl("");
    setBranch("main");
    setFile(null);
    setVia("path");
    setError(null);
    onClose();
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!realApi && !URL_PATTERN.test(url.trim())) {
      setError("Enter a repository URL like https://github.com/owner/name.");
      return;
    }
    if (realApi && via === "path" && !url.trim().startsWith("/")) {
      setError("Enter the absolute path of a folder on the machine running the backend, for example /home/me/project.");
      return;
    }
    if (realApi && via === "archive" && !file) {
      setError("Choose a .zip, .tar.gz, .tar.bz2 or .tar.xz file.");
      return;
    }
    setBusy(true);
    try {
      const repo =
        realApi && via === "archive" && file
          ? await source.uploadRepository(file)
          : await source.addRepository({ url: url.trim(), defaultBranch: realApi ? null : branch.trim() || "main" });
      notify(`Added ${repo.name}.`);
      reload();
      select(repo.id);
      close();
    } catch (err) {
      setError(describeError(err).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={close}
      title="Add repository"
      description="CodeScope only reads source files to analyse them. It never runs, installs or modifies repository code."
      footer={
        <>
          <Button onClick={close}>Cancel</Button>
          <Button variant="primary" type="submit" form="add-repo-form" loading={busy}>{realApi && via === "archive" ? "Upload and add" : "Add repository"}</Button>
        </>
      }
    >
      <form id="add-repo-form" onSubmit={(e) => void submit(e)} className="space-y-4" noValidate>
        {realApi ? (
          <>
            <Segmented<AddVia> label="Source" value={via} onChange={(v) => { setVia(v); setError(null); }} options={[{ value: "path", label: "Local folder" }, { value: "archive", label: "Upload archive" }]} />
            {via === "path" ? (
              <Field label="Folder path" error={error} hint="Absolute path on the machine running the backend. Remote Git URLs aren't supported yet.">
                {(a) => <TextInput {...a} data-autofocus value={url} onChange={(e) => setUrl(e.target.value)} placeholder="/home/me/projects/my-app" autoComplete="off" spellCheck={false} />}
              </Field>
            ) : (
              <Field label="Archive" error={error} hint="A .zip or .tar archive of the source. It is unpacked into a read-only snapshot and never executed.">
                {(a) => <input {...a} data-autofocus type="file" accept=".zip,.tar,.gz,.tgz,.bz2,.xz" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="block w-full text-[13px] text-muted file:mr-3 file:rounded-md file:border file:border-line file:bg-raised file:px-3 file:py-1.5 file:text-[13px] file:text-fg" />}
              </Field>
            )}
          </>
        ) : (
          <>
            <Field label="Repository URL" error={error} hint="HTTPS URL of a GitHub, GitLab or Bitbucket repository (sample data only).">
              {(a) => <TextInput {...a} data-autofocus type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://github.com/owner/name" autoComplete="off" />}
            </Field>
            <Field label="Default branch">{(a) => <TextInput {...a} value={branch} onChange={(e) => setBranch(e.target.value)} autoComplete="off" />}</Field>
          </>
        )}
      </form>
    </Modal>
  );
}
