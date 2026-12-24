import { useMemo, useState } from "react";
import { AlertTriangle, ArrowRight, CheckCircle2, PackageSearch } from "lucide-react";
import type { DependencyGraph, ExternalPackage } from "@/domain/types";
import { RepoData } from "@/app/RepoData";
import { GraphView, type GraphLink, type GraphNode } from "@/shared/charts/GraphView";
import { SERIES } from "@/shared/charts/utils";
import { formatInt, formatRelative } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/Badge";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { type Column, DataTable } from "@/shared/ui/DataTable";
import { SearchInput, Segmented, Select } from "@/shared/ui/fields";
import { MetricCard } from "@/shared/ui/MetricCard";
import { PageHeader } from "@/shared/ui/PageHeader";
import { DashboardSkeleton, EmptyState } from "@/shared/ui/states";

export function DependenciesPage() {
  return (
    <RepoData load={(s, r, signal) => s.getDependencies(r.id, { signal })} skeleton={<><PageHeader title="Dependencies" /><DashboardSkeleton /></>}>
      {(g, repo) => (
        <>
          <PageHeader title="Dependencies" description={<>How modules in <span className="text-fg">{repo.name}</span> depend on each other and on third-party packages, from the analysis {formatRelative(g.analyzedAt)}.</>} />
          <DependenciesBody g={g} />
        </>
      )}
    </RepoData>
  );
}

function DependenciesBody({ g }: { g: DependencyGraph }) {
  const [view, setView] = useState<"graph" | "packages">("graph");
  const behind = g.packages.filter((p) => p.latest && p.latest !== p.version).length;
  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Modules" value={g.nodes.length} hint={`${formatInt(g.nodes.reduce((a, n) => a + n.files, 0))} files`} />
        <MetricCard label="Internal dependencies" value={g.edges.length} hint={`${g.edges.reduce((a, e) => a + e.weight, 0)} imports`} />
        <MetricCard label="Circular groups" value={g.cycles.length} hint={g.cycles.length ? "Break these first" : "None found"} />
        <MetricCard label="Packages behind latest" value={behind} hint={`of ${g.packages.length} third-party`} />
      </div>
      <Segmented label="Dependency view" value={view} onChange={setView} options={[{ value: "graph", label: "Module graph" }, { value: "packages", label: `Packages (${g.packages.length})` }]} />
      {view === "graph" ? <GraphSection g={g} /> : <PackagesSection packages={g.packages} />}
    </div>
  );
}

function GraphSection({ g }: { g: DependencyGraph }) {
  const [selected, setSelected] = useState<string | null>(null);
  const layerIds = useMemo(() => Array.from(new Set(g.nodes.map((n) => n.layerId ?? "other"))), [g.nodes]);
  const cycleOf = useMemo(() => new Map(g.cycles.flatMap((c, i) => c.map((id) => [id, i] as const))), [g.cycles]);
  const nodes: GraphNode[] = useMemo(() => g.nodes.map((n) => ({ id: n.id, label: n.label, size: n.loc, group: layerIds.indexOf(n.layerId ?? "other"), groupLabel: n.layerId ?? "other" })), [g.nodes, layerIds]);
  const links: GraphLink[] = useMemo(() => g.edges.map((e) => ({ ...e, cyclic: cycleOf.has(e.source) && cycleOf.get(e.source) === cycleOf.get(e.target) })), [g.edges, cycleOf]);
  const node = g.nodes.find((n) => n.id === selected);
  const out = g.edges.filter((e) => e.source === selected);
  const inc = g.edges.filter((e) => e.target === selected);

  if (g.nodes.length === 0) return <Card><EmptyState icon={<PackageSearch />} title="No modules found" description="The analysis didn't detect internal modules." /></Card>;

  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card className="lg:col-span-2">
        <CardHeader title="Module graph" description="Arrows point from the importing module to the one it imports. Node size is lines of code." />
        <CardBody>
          <ul className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Legend">
            {layerIds.map((l, i) => (
              <li key={l} className="inline-flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-full" style={{ background: SERIES[i % SERIES.length] }} />{l}</li>
            ))}
            <li className="inline-flex items-center gap-1.5"><span aria-hidden className="h-0 w-4 border-t-2 border-dashed border-critical" />Circular dependency</li>
          </ul>
          <div className="scroll-thin relative overflow-x-auto rounded-md border border-line bg-canvas"><GraphView nodes={nodes} links={links} selectedId={selected} onSelect={setSelected} ariaLabel="Module dependency graph. Each module is a button; select one to see its dependencies." /></div>
        </CardBody>
      </Card>

      <div className="space-y-4">
        <Card>
          <CardHeader title={node ? node.label : "Module details"} description={node ? `${node.layerId ?? "no layer"} · ${formatInt(node.loc)} lines · ${node.files} files` : undefined} />
          <CardBody className="text-[13px]">
            {!node ? (
              <p className="text-muted">Select a module in the graph to see what it imports and what imports it.</p>
            ) : (
              <div className="space-y-4">
                <EdgeList title="Imports" edges={out} pick="target" />
                <EdgeList title="Imported by" edges={inc} pick="source" />
              </div>
            )}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Circular dependencies" description={g.cycles.length ? "Modules that depend on each other." : undefined} />
          <CardBody className="text-[13px]">
            {g.cycles.length === 0 ? (
              <p className="flex items-center gap-2 text-good-text"><CheckCircle2 aria-hidden className="size-4" /> No circular dependencies.</p>
            ) : (
              <ul className="space-y-2">
                {g.cycles.map((c) => (
                  <li key={c.join(",")} className="rounded-md border border-line p-2.5">
                    <p className="mb-1.5 flex items-center gap-1.5 text-xs font-medium text-serious-text"><AlertTriangle aria-hidden className="size-3.5" /> {c.length} modules</p>
                    <p className="font-mono text-xs break-words text-fg">{c.join(" ↔ ")}</p>
                  </li>
                ))}
              </ul>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

function EdgeList({ title, edges, pick }: { title: string; edges: DependencyGraph["edges"]; pick: "source" | "target" }) {
  return (
    <div>
      <h3 className="mb-1.5 text-xs font-medium text-muted">{title} ({edges.length})</h3>
      {edges.length === 0 ? <p className="text-muted">None</p> : (
        <ul className="space-y-1">
          {[...edges].sort((a, b) => b.weight - a.weight).map((e) => (
            <li key={`${e.source}>${e.target}`} className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-mono text-xs text-fg"><ArrowRight aria-hidden className="size-3 text-subtle" />{e[pick]}</span>
              <span className="tnum text-xs text-muted">{e.weight} import{e.weight === 1 ? "" : "s"}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function PackagesSection({ packages }: { packages: ExternalPackage[] }) {
  const [query, setQuery] = useState("");
  const [scope, setScope] = useState<"all" | "runtime" | "dev">("all");
  const rows = packages.filter((p) => (scope === "all" || p.scope === scope) && p.name.toLowerCase().includes(query.trim().toLowerCase()));
  const columns: Column<ExternalPackage>[] = [
    { id: "name", header: "Package", sortValue: (p) => p.name, cell: (p) => <span className="font-medium text-fg">{p.name}</span> },
    { id: "version", header: "Version", cell: (p) => <code className="bg-transparent p-0">{p.version}</code> },
    { id: "latest", header: "Latest", hideBelow: "sm", cell: (p) => (p.latest ? <code className="bg-transparent p-0">{p.latest}</code> : <span className="text-subtle">unknown</span>) },
    { id: "status", header: "Status", sortValue: (p) => (p.latest && p.latest !== p.version ? 1 : 0), cell: (p) => (p.latest && p.latest !== p.version ? <Badge tone="warn" icon={<AlertTriangle aria-hidden className="size-3" />}>Behind</Badge> : <Badge tone="good" icon={<CheckCircle2 aria-hidden className="size-3" />}>Current</Badge>) },
    { id: "scope", header: "Scope", hideBelow: "md", sortValue: (p) => p.scope, cell: (p) => <span className="capitalize text-muted">{p.scope}</span> },
    { id: "dependents", header: "Imported by", align: "right", hideBelow: "md", sortValue: (p) => p.dependents, cell: (p) => p.dependents },
    { id: "license", header: "License", hideBelow: "lg", cell: (p) => <span className="text-muted">{p.license ?? "—"}</span> },
  ];
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3 border-b border-line p-3">
        <SearchInput value={query} onChange={setQuery} placeholder="Package name" label="Search packages" className="w-full sm:w-64" />
        <Select aria-label="Filter by scope" value={scope} onChange={(e) => setScope(e.target.value as typeof scope)} className="w-full sm:w-40">
          <option value="all">All scopes</option><option value="runtime">Runtime</option><option value="dev">Development</option>
        </Select>
      </div>
      <DataTable columns={columns} rows={rows} rowKey={(p) => `${p.name}@${p.version}`} caption="Third-party packages" defaultSort={{ columnId: "status", direction: "desc" }} empty={<EmptyState icon={<PackageSearch />} title={packages.length ? "No packages match" : "No third-party packages detected"} description={packages.length ? "Try a different name or scope." : "This repository doesn't declare external dependencies."} />} />
    </Card>
  );
}
