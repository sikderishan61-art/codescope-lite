import { useMemo, useState } from "react";
import { AlertOctagon, Check, Minus } from "lucide-react";
import type { ArchitectureModule, ArchitectureReport, ArchitectureViolation } from "@/domain/types";
import { RepoData } from "@/app/RepoData";
import { cn } from "@/shared/lib/cn";
import { formatCompact, formatRelative, scoreTone } from "@/shared/lib/format";
import { Badge } from "@/shared/ui/Badge";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { type Column, DataTable } from "@/shared/ui/DataTable";
import { MetricCard } from "@/shared/ui/MetricCard";
import { PageHeader } from "@/shared/ui/PageHeader";
import { DashboardSkeleton, EmptyState } from "@/shared/ui/states";

export function ArchitecturePage() {
  return (
    <RepoData load={(s, r, signal) => s.getArchitecture(r.id, { signal })} skeleton={<><PageHeader title="Architecture" /><DashboardSkeleton /></>}>
      {(a, repo) => (
        <>
          <PageHeader title="Architecture" description={<>Layers and dependency rules in <span className="text-fg">{repo.name}</span>, from the analysis {formatRelative(a.analyzedAt)}.</>} />
          <ArchitectureBody a={a} />
        </>
      )}
    </RepoData>
  );
}

const TEXT_TONE = { good: "text-good-text", warn: "text-warn-text", serious: "text-serious-text", critical: "text-critical-text" } as const;

type Relation = "selected" | "uses" | "violates" | "usedBy" | "none";

function ArchitectureBody({ a }: { a: ArchitectureReport }) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const layerOf = useMemo(() => new Map(a.modules.map((m) => [m.id, m.layerId] as const)), [a.modules]);
  const violating = useMemo(() => new Set(a.violations.map((v) => `${v.fromModuleId}>${v.toModuleId}`)), [a.violations]);
  const selected = a.modules.find((m) => m.id === selectedId) ?? null;

  const relation = (m: ArchitectureModule): Relation => {
    if (!selected) return "none";
    if (m.id === selected.id) return "selected";
    if (violating.has(`${selected.id}>${m.id}`)) return "violates";
    if (a.edges.some((e) => e.source === selected.id && e.target === m.id)) return "uses";
    if (a.edges.some((e) => e.source === m.id && e.target === selected.id)) return "usedBy";
    return "none";
  };

  // Matrix of import counts and rule state between layers.
  const matrix = useMemo(() => {
    const counts = new Map<string, number>();
    for (const e of a.edges) {
      const from = layerOf.get(e.source);
      const to = layerOf.get(e.target);
      if (from && to && from !== to) counts.set(`${from}>${to}`, (counts.get(`${from}>${to}`) ?? 0) + e.weight);
    }
    return counts;
  }, [a.edges, layerOf]);
  const ruleAllowed = new Map(a.rules.map((r) => [r.id, r.allowed] as const));

  const violationColumns: Column<ArchitectureViolation>[] = [
    { id: "dep", header: "Dependency", sortValue: (v) => v.fromModuleId, cell: (v) => <span className="font-mono text-xs text-fg">{v.fromModuleId} → {v.toModuleId}</span> },
    { id: "rule", header: "Broken rule", hideBelow: "sm", cell: (v) => <span className="text-muted">{v.ruleId.replace(">", " → ")}</span> },
    { id: "count", header: "Imports", align: "right", sortValue: (v) => v.importCount, cell: (v) => v.importCount },
    { id: "ex", header: "Example file", hideBelow: "lg", cell: (v) => <code className="bg-transparent p-0 text-xs break-all">{v.examples[0] ?? "—"}</code> },
  ];

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <MetricCard label="Layers" value={a.layers.length} />
        <MetricCard label="Modules" value={a.modules.length} />
        <MetricCard label="Allowed rules" value={a.rules.filter((r) => r.allowed).length} hint={`of ${a.rules.length} layer pairs`} />
        <MetricCard label="Rule violations" value={a.violations.length} hint={a.violations.length ? "Imports against the rules" : "Architecture is consistent"} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Layers" description="Higher layers may depend on lower ones. Select a module to see how it connects." />
          <CardBody className="space-y-3">
            <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted" aria-label="Legend">
              <li className="inline-flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-sm border-2 border-accent" />Imports (allowed)</li>
              <li className="inline-flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-sm border-2 border-dashed border-critical" />Imports against rules</li>
              <li className="inline-flex items-center gap-1.5"><span aria-hidden className="size-2.5 rounded-sm bg-accent-soft ring-1 ring-line-strong" />Imported by selection</li>
            </ul>
            {a.layers.map((layer) => {
              const mods = a.modules.filter((m) => m.layerId === layer.id);
              return (
                <section key={layer.id} aria-label={`${layer.label} layer`} className="rounded-md border border-line bg-canvas p-3">
                  <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-3">
                    <h3 className="text-[13px] font-semibold text-fg">{layer.label}</h3>
                    <p className="text-xs text-muted">{layer.description}</p>
                  </div>
                  <ul className="flex flex-wrap gap-2">
                    {mods.map((m) => {
                      const rel = relation(m);
                      return (
                        <li key={m.id} style={{ flexGrow: Math.max(1, Math.round(m.loc / 1000)), flexBasis: "9rem" }}>
                          <button
                            type="button"
                            aria-pressed={rel === "selected"}
                            onClick={() => setSelectedId(rel === "selected" ? null : m.id)}
                            className={cn(
                              "relative h-full w-full rounded-md border-2 bg-surface px-3 py-2 text-left transition-colors hover:bg-hover",
                              rel === "none" && "border-line",
                              rel === "selected" && "border-fg",
                              rel === "uses" && "border-accent",
                              rel === "violates" && "border-dashed border-critical",
                              rel === "usedBy" && "border-line bg-accent-soft",
                              selected && rel === "none" && "opacity-50",
                            )}
                          >
                            <span className="flex items-center justify-between gap-2">
                              <span className="truncate font-mono text-[13px] font-medium text-fg">{m.label}</span>
                              <span className={cn("tnum text-xs font-semibold", TEXT_TONE[scoreTone(m.healthScore)])} title="Maintainability index">{m.healthScore}</span>
                            </span>
                            <span className="tnum mt-0.5 block text-xs text-muted">{formatCompact(m.loc)} lines · {m.files} files</span>
                            {rel === "violates" ? <span className="mt-1 flex items-center gap-1 text-xs font-medium text-critical-text"><AlertOctagon aria-hidden className="size-3" /> Breaks a layer rule</span> : null}
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              );
            })}
          </CardBody>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader title={selected ? selected.label : "Module details"} description={selected ? a.layers.find((l) => l.id === selected.layerId)?.label : undefined} />
            <CardBody className="text-[13px]">
              {!selected ? <p className="text-muted">Select a module to highlight what it imports and what imports it.</p> : (
                <div className="space-y-3">
                  <p className="text-muted">{selected.description}</p>
                  <Links title="Imports" edges={a.edges.filter((e) => e.source === selected.id)} pick="target" bad={(id) => violating.has(`${selected.id}>${id}`)} />
                  <Links title="Imported by" edges={a.edges.filter((e) => e.target === selected.id)} pick="source" bad={(id) => violating.has(`${id}>${selected.id}`)} />
                </div>
              )}
            </CardBody>
          </Card>
        </div>
      </div>

      <Card>
        <CardHeader title="Layer rules" description="Imports between layers. A check means the direction is allowed; a warning marks imports that break the rules." />
        <div className="scroll-thin relative overflow-x-auto">
          <table className="w-full min-w-[32rem] border-collapse text-[13px]">
            <caption className="sr-only">Import counts between layers and whether each direction is allowed</caption>
            <thead>
              <tr className="border-b border-line">
                <th scope="col" className="px-4 py-2 text-left text-xs font-medium text-muted">From ↓ / To →</th>
                {a.layers.map((l) => <th key={l.id} scope="col" className="px-3 py-2 text-center text-xs font-medium text-muted">{l.label}</th>)}
              </tr>
            </thead>
            <tbody>
              {a.layers.map((from) => (
                <tr key={from.id} className="border-b border-line last:border-b-0">
                  <th scope="row" className="px-4 py-2.5 text-left font-medium text-fg">{from.label}</th>
                  {a.layers.map((to) => {
                    if (from.id === to.id) return <td key={to.id} className="px-3 py-2.5 text-center text-subtle"><span aria-hidden>·</span><span className="sr-only">same layer</span></td>;
                    const count = matrix.get(`${from.id}>${to.id}`) ?? 0;
                    const allowed = ruleAllowed.get(`${from.id}>${to.id}`) ?? false;
                    return (
                      <td key={to.id} className="px-3 py-2.5 text-center">
                        {allowed ? (
                          <span className="inline-flex items-center gap-1 text-good-text"><Check aria-hidden className="size-3.5" /><span className="tnum">{count || ""}</span><span className="sr-only">{count} imports, allowed</span></span>
                        ) : count > 0 ? (
                          <Badge tone="critical" icon={<AlertOctagon aria-hidden className="size-3" />}>{count}<span className="sr-only"> imports, not allowed</span></Badge>
                        ) : (
                          <span className="text-subtle"><Minus aria-hidden className="mx-auto size-3.5" /><span className="sr-only">not allowed, no imports</span></span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card>
        <CardHeader title="Violations" description="Imports that go against the layer rules." />
        <DataTable columns={violationColumns} rows={a.violations} rowKey={(v) => v.id} caption="Architecture rule violations" defaultSort={{ columnId: "count", direction: "desc" }} empty={<EmptyState icon={<Check />} title="No violations" description="Every import follows the layer rules." />} />
      </Card>
    </div>
  );
}

function Links({ title, edges, pick, bad }: { title: string; edges: ArchitectureReport["edges"]; pick: "source" | "target"; bad: (id: string) => boolean }) {
  return (
    <div>
      <h3 className="mb-1 text-xs font-medium text-muted">{title} ({edges.length})</h3>
      {edges.length === 0 ? <p className="text-muted">None</p> : (
        <ul className="space-y-1">
          {edges.map((e) => (
            <li key={`${e.source}>${e.target}`} className="flex items-center justify-between gap-2">
              <span className={cn("font-mono text-xs", bad(e[pick]) ? "text-critical-text" : "text-fg")}>{e[pick]}{bad(e[pick]) ? <span className="sr-only"> (breaks a layer rule)</span> : null}</span>
              {bad(e[pick]) ? <AlertOctagon aria-hidden className="size-3.5 text-critical-text" /> : <span className="tnum text-xs text-muted">{e.weight}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
