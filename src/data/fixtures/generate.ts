/**
 * DEVELOPMENT FIXTURE — NOT REAL ANALYSIS.
 * Deterministically generates one coherent dataset per fictional repository so every screen
 * (overview, health, complexity, dependencies, architecture, history) agrees with the others.
 */
import type {
  AnalysisRun,
  AnalysisStage,
  ArchitectureReport,
  ArchitectureViolation,
  CodeHealthReport,
  ComplexityReport,
  DependencyGraph,
  DistributionBucket,
  FileComplexity,
  FunctionComplexity,
  HealthCategory,
  HealthIssue,
  Hotspot,
  LanguageShare,
  Overview,
  OverviewMetrics,
  Severity,
  TimePoint,
} from "@/domain/types";
import { findCycles } from "@/shared/lib/graph";
import { gradeFor } from "@/shared/lib/format";
import { createRng, type Rng } from "./prng";
import { ALLOWED_LAYER_DEPS, LAYERS, type ModuleSpec, type RepoSpec } from "./specs";

export const COMPLEXITY_THRESHOLD = 10;
const FIXTURE_NOTE = "Sample data from a development fixture; nothing here was measured from real code.";
const DAY = 86_400_000;
const RUN_COUNT = 12;

export interface Dataset {
  languages: LanguageShare[];
  overview: Overview;
  health: CodeHealthReport;
  complexity: ComplexityReport;
  dependencies: DependencyGraph;
  architecture: ArchitectureReport;
  /** Newest first. */
  runs: AnalysisRun[];
}

const NOUNS = [
  "invoice", "ledger", "payment", "refund", "tax", "currency", "customer", "subscription", "plan", "usage",
  "meter", "proration", "discount", "coupon", "webhook", "retry", "queue", "audit", "report", "export",
  "import", "sync", "cache", "session", "token", "policy", "rate", "limit", "schedule", "notification",
  "template", "balance", "account", "contract", "quota", "event", "metric", "filter", "batch", "record",
];
const ROLES = [
  "handler", "builder", "resolver", "mapper", "client", "adapter", "validator", "serializer", "registry",
  "manager", "processor", "calculator", "scheduler", "factory", "loader", "formatter", "service", "store",
];
const VERBS = [
  "parse", "build", "validate", "compute", "apply", "resolve", "load", "save", "render", "handle",
  "format", "merge", "normalize", "dispatch", "reconcile", "collect", "emit", "verify",
];

const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n));
const round1 = (n: number) => Math.round(n * 10) / 10;

function fileName(spec: RepoSpec, module: ModuleSpec, used: Set<string>, rng: Rng): string {
  for (let attempt = 0; attempt < 50; attempt++) {
    const a = rng.pick(NOUNS);
    const b = rng.pick(ROLES);
    const base =
      spec.language === "Python"
        ? `${a}_${b}`
        : module.id === "components" || module.id === "pages"
          ? `${a[0]?.toUpperCase()}${a.slice(1)}${b[0]?.toUpperCase()}${b.slice(1)}`
          : `${a}${b[0]?.toUpperCase()}${b.slice(1)}`;
    const ext = spec.language === "Python" ? ".py" : module.layerId === "interface" ? ".tsx" : ".ts";
    const dir = spec.language === "Python" ? `src/${spec.name.split("/")[1]?.replace(/-/g, "_")}/${module.id}` : `src/${module.id}`;
    const path = `${dir}/${base}${ext}`;
    if (!used.has(path)) {
      used.add(path);
      return path;
    }
  }
  throw new Error("could not generate a unique file name");
}

/** Fixture files always carry churn and a maintainability index (real analyses may not). */
type FixtureFile = FileComplexity & { maintainabilityIndex: number; commits90d: number };

function generateFiles(spec: RepoSpec, rng: Rng): FixtureFile[] {
  const used = new Set<string>();
  const files: FixtureFile[] = [];
  for (const module of spec.modules) {
    for (let i = 0; i < module.files; i++) {
      const path = fileName(spec, module, used, rng);
      const loc = Math.round(clamp(module.avgLoc * Math.exp(rng.gaussian() * 0.5), 18, 950));
      const count = clamp(Math.round(loc / 26 + rng.gaussian()), 1, 40);
      const functions: FunctionComplexity[] = [];
      let line = 8;
      for (let f = 0; f < count; f++) {
        const flocBase = Math.max(3, Math.round(loc / count + rng.gaussian() * 3));
        const spike = rng.next() < 0.04 * module.bias ? rng.int(8, 26) : 0;
        const cyc = clamp(
          Math.round(Math.exp(Math.log(2.6 * module.bias) + rng.gaussian() * 0.62)) + spike,
          1,
          58,
        );
        functions.push({
          name: `${rng.pick(VERBS)}_${rng.pick(NOUNS)}`,
          kind: "function",
          line,
          endLine: line + flocBase - 1,
          loc: flocBase,
          params: rng.int(0, 5),
          cyclomatic: cyc,
          rank: cyc <= 5 ? "A" : cyc <= 10 ? "B" : cyc <= 20 ? "C" : cyc <= 30 ? "D" : cyc <= 40 ? "E" : "F",
          cognitive: Math.round(cyc * (1.1 + rng.next() * 0.9)),
          maxNesting: Math.min(6, Math.ceil(cyc / 5)),
        });
        line += flocBase + 2;
      }
      const cycs = functions.map((f) => f.cyclomatic);
      const cyclomaticMax = Math.max(...cycs);
      const cyclomaticAvg = cycs.reduce((a, b) => a + b, 0) / cycs.length;
      const mi = clamp(Math.round(120 - 6.5 * Math.log(loc) - 1.4 * cyclomaticAvg - 0.8 * cyclomaticMax), 12, 100);
      files.push({
        path,
        module: module.id,
        language: spec.language,
        loc,
        functionCount: count,
        cyclomaticMax,
        cyclomaticAvg: round1(cyclomaticAvg),
        cognitiveTotal: functions.reduce((a, f) => a + f.cognitive, 0),
        maintainabilityIndex: mi,
        maintainabilityRank: mi >= 20 ? "A" : mi >= 10 ? "B" : "C",
        commits90d: clamp(Math.round(Math.exp(rng.gaussian() * 0.8) * 3 * Math.pow(module.bias, 0.8)), 0, 60),
        functions: functions.sort((a, b) => b.cyclomatic - a.cyclomatic),
      });
    }
  }
  return files;
}

function percentile(sorted: number[], p: number): number {
  if (sorted.length === 0) return 0;
  const idx = Math.min(sorted.length - 1, Math.ceil(p * sorted.length) - 1);
  return sorted[Math.max(0, idx)] ?? 0;
}

function distribution(values: number[]): DistributionBucket[] {
  const defs: Array<[string, number, number | null]> = [
    ["1–5", 1, 5],
    ["6–10", 6, 10],
    ["11–20", 11, 20],
    ["21–30", 21, 30],
    ["31+", 31, null],
  ];
  return defs.map(([label, min, max]) => ({
    label,
    min,
    max,
    count: values.filter((v) => v >= min && (max === null || v <= max)).length,
  }));
}

function sha(rng: Rng): string {
  return rng.hex(40);
}

function buildRuns(spec: RepoSpec, finalScore: number, final: { files: number; loc: number; issues: number }, now: number, rng: Rng): AnalysisRun[] {
  const runs: AnalysisRun[] = [];
  const stageDefs: Array<[string, string]> = [
    ["fetch", "Fetch repository"],
    ["parse", "Parse source files"],
    ["metrics", "Compute complexity metrics"],
    ["graph", "Build dependency graph"],
    ["score", "Score code health"],
  ];
  const triggers = ["push", "schedule", "manual", "push"] as const;
  for (let i = 0; i < RUN_COUNT; i++) {
    const age = (RUN_COUNT - 1 - i) * 5.5 * DAY + 0.8 * DAY;
    const startedAt = now - age;
    const failed = i === 4;
    const progress = 0.88 + (0.12 * i) / (RUN_COUNT - 1);
    const total = Math.round(38_000 + rng.next() * 30_000);
    const stages: AnalysisStage[] = stageDefs.map(([id, label], idx) => {
      if (failed) {
        const status = idx < 2 ? "done" : idx === 2 ? "failed" : "skipped";
        return {
          id,
          label,
          status,
          durationMs: status === "done" ? Math.round(total * 0.18) : status === "failed" ? 4200 : null,
          detail: status === "failed" ? "2 files could not be parsed" : null,
        };
      }
      const weights = [0.08, 0.3, 0.32, 0.2, 0.1];
      return { id, label, status: "done", durationMs: Math.round(total * (weights[idx] ?? 0.1)), detail: null };
    });
    const durationMs = failed ? stages.reduce((a, s) => a + (s.durationMs ?? 0), 0) : total;
    const score = failed ? null : Math.round(clamp(finalScore - (RUN_COUNT - 1 - i) * 0.9 + rng.gaussian() * 1.4, 20, 99));
    runs.push({
      id: `run_${spec.id.replace(/^repo_/, "")}_${String(i + 1).padStart(2, "0")}`,
      repositoryId: spec.id,
      status: failed ? "failed" : "succeeded",
      trigger: rng.pick(triggers),
      branch: "main",
      commitSha: sha(rng),
      startedAt: new Date(startedAt).toISOString(),
      finishedAt: new Date(startedAt + durationMs).toISOString(),
      durationMs,
      healthScore: i === RUN_COUNT - 1 ? finalScore : score,
      filesAnalyzed: failed ? null : Math.round(final.files * progress),
      loc: failed ? null : Math.round(final.loc * progress),
      issuesFound: failed ? null : Math.round(final.issues * (1.5 - 0.5 * progress) ),
      errorMessage: failed ? "Parser failed on 2 files with unsupported syntax; the run was stopped before metrics were computed." : null,
      stages,
      toolStatuses: [],
      warnings: [],
      degraded: false,
      engineVersion: null,
    });
  }
  const last = runs[runs.length - 1];
  if (last) last.issuesFound = final.issues;
  return runs.reverse();
}

export function buildDataset(spec: RepoSpec, now: number): Dataset {
  const rng = createRng(spec.seed);
  const files = generateFiles(spec, rng);
  const moduleById = new Map(spec.modules.map((m) => [m.id, m] as const));

  // ---- complexity
  const allFunctions = files.flatMap((f) => f.functions);
  const cycs = allFunctions.map((f) => f.cyclomatic).sort((a, b) => a - b);
  const totalLoc = files.reduce((a, f) => a + f.loc, 0);
  const avgCyc = cycs.reduce((a, b) => a + b, 0) / cycs.length;
  const over = allFunctions.filter((f) => f.cyclomatic > COMPLEXITY_THRESHOLD).length;
  const miWeighted = files.reduce((a, f) => a + f.maintainabilityIndex * f.loc, 0) / totalLoc;
  const runId = `run_${spec.id.replace(/^repo_/, "")}_${String(RUN_COUNT).padStart(2, "0")}`;
  const analyzedAt = new Date(now - 0.8 * DAY).toISOString();

  const complexity: ComplexityReport = {
    repositoryId: spec.id,
    runId,
    analyzedAt,
    cognitiveThreshold: 15,
    filesTotal: files.length,
    truncated: false,
    classes: [],
    limitations: [FIXTURE_NOTE],
    threshold: COMPLEXITY_THRESHOLD,
    summary: {
      avgCyclomatic: round1(avgCyc),
      p90Cyclomatic: percentile(cycs, 0.9),
      maxCyclomatic: cycs[cycs.length - 1] ?? 0,
      avgCognitive: round1(allFunctions.reduce((a, f) => a + f.cognitive, 0) / allFunctions.length),
      functionsOverThreshold: over,
      totalFunctions: allFunctions.length,
    },
    distribution: distribution(cycs),
    files: files.sort((a, b) => b.cyclomaticMax - a.cyclomaticMax),
  };

  // ---- dependencies
  const moduleLoc = new Map<string, { loc: number; files: number }>();
  for (const f of files) {
    const cur = moduleLoc.get(f.module) ?? { loc: 0, files: 0 };
    moduleLoc.set(f.module, { loc: cur.loc + f.loc, files: cur.files + 1 });
  }
  const nodes: DependencyGraph["nodes"] = spec.modules.map((m) => ({
    id: m.id,
    label: m.id,
    kind: "module",
    loc: moduleLoc.get(m.id)?.loc ?? 0,
    files: moduleLoc.get(m.id)?.files ?? 0,
    layerId: m.layerId,
  }));
  const edges = spec.deps.map(([source, target, weight]) => ({ source, target, weight }));
  const cycles = findCycles(
    nodes.map((n) => n.id),
    edges,
  );
  const dependencies: DependencyGraph = {
    repositoryId: spec.id,
    runId,
    analyzedAt,
    nodes,
    edges,
    cycles,
    packages: spec.packages,
  };

  // ---- architecture
  const allowed = new Set(ALLOWED_LAYER_DEPS.map(([a, b]) => `${a}>${b}`));
  const rules = LAYERS.flatMap((from) =>
    LAYERS.filter((to) => to.id !== from.id).map((to) => ({
      id: `${from.id}>${to.id}`,
      fromLayerId: from.id,
      toLayerId: to.id,
      allowed: allowed.has(`${from.id}>${to.id}`),
    })),
  );
  const violations: ArchitectureViolation[] = [];
  for (const e of edges) {
    const from = moduleById.get(e.source);
    const to = moduleById.get(e.target);
    if (!from || !to || from.layerId === to.layerId) continue;
    const ruleId = `${from.layerId}>${to.layerId}`;
    if (allowed.has(ruleId)) continue;
    const sample = files.filter((f) => f.module === e.source).slice(0, 2);
    violations.push({
      id: `vio_${e.source}_${e.target}`,
      ruleId,
      fromModuleId: e.source,
      toModuleId: e.target,
      importCount: e.weight,
      examples: sample.map((f) => f.path),
    });
  }
  const moduleHealth = (id: string) => {
    const fs = files.filter((f) => f.module === id);
    const loc = fs.reduce((a, f) => a + f.loc, 0) || 1;
    return Math.round(fs.reduce((a, f) => a + f.maintainabilityIndex * f.loc, 0) / loc);
  };
  const architecture: ArchitectureReport = {
    repositoryId: spec.id,
    runId,
    analyzedAt,
    layers: LAYERS.filter((l) => spec.modules.some((m) => m.layerId === l.id)),
    modules: spec.modules.map((m) => ({
      id: m.id,
      label: m.id,
      layerId: m.layerId,
      loc: moduleLoc.get(m.id)?.loc ?? 0,
      files: moduleLoc.get(m.id)?.files ?? 0,
      healthScore: moduleHealth(m.id),
      description: m.description,
    })),
    edges,
    rules: rules.filter((r) => spec.modules.some((m) => m.layerId === r.fromLayerId) && spec.modules.some((m) => m.layerId === r.toLayerId)),
    violations,
  };

  // ---- issues
  const issues: HealthIssue[] = [];
  let n = 0;
  const add = (i: Omit<HealthIssue, "id" | "endLine" | "column" | "tool" | "suggestion" | "data">) =>
    issues.push({
      id: `iss_${String(++n).padStart(3, "0")}`,
      endLine: null,
      column: null,
      tool: "sample-fixture",
      suggestion: null,
      data: {},
      ...i,
    });
  for (const f of complexity.files) {
    for (const fn of f.functions) {
      if (fn.cyclomatic <= COMPLEXITY_THRESHOLD) break;
      const ratio = fn.cyclomatic / COMPLEXITY_THRESHOLD;
      const severity: Severity = ratio >= 2.5 ? "critical" : ratio >= 1.8 ? "serious" : "warning";
      add({
        rule: "complexity/high-cyclomatic",
        severity,
        categoryId: "complexity",
        title: `High cyclomatic complexity (${fn.cyclomatic})`,
        message: `\`${fn.name}\` has ${fn.cyclomatic} independent paths (threshold ${COMPLEXITY_THRESHOLD}). Split it into smaller functions.`,
        path: f.path,
        line: fn.line,
      });
    }
    if (f.loc > 520) {
      add({
        rule: "maintainability/large-file",
        severity: "warning",
        categoryId: "maintainability",
        title: `Large file (${f.loc} lines)`,
        message: "Files this size are hard to review. Consider splitting by responsibility.",
        path: f.path,
        line: null,
      });
    }
  }
  for (const c of cycles) {
    add({
      rule: "dependencies/circular-import",
      severity: "serious",
      categoryId: "dependencies",
      title: `Circular dependency between ${c.length} modules`,
      message: `Modules ${c.join(", ")} depend on each other, which blocks independent testing and change.`,
      path: c[0] ?? "",
      line: null,
    });
  }
  for (const v of violations) {
    add({
      rule: "architecture/layer-violation",
      severity: v.ruleId === "domain>infrastructure" ? "critical" : "serious",
      categoryId: "architecture",
      title: `${v.fromModuleId} imports ${v.toModuleId} against layer rules`,
      message: `${v.ruleId.replace(">", " → ")} is not an allowed dependency (${v.importCount} import${v.importCount === 1 ? "" : "s"}).`,
      path: v.examples[0] ?? v.fromModuleId,
      line: null,
    });
  }
  const docFiles = rng.int(5, 8);
  for (let i = 0; i < docFiles; i++) {
    const f = complexity.files[rng.int(0, complexity.files.length - 1)];
    if (!f) continue;
    add({
      rule: "documentation/missing-docstring",
      severity: "info",
      categoryId: "documentation",
      title: "Public function without documentation",
      message: `\`${f.functions[0]?.name ?? "function"}\` is public but has no docstring or comment.`,
      path: f.path,
      line: f.functions[0]?.line ?? null,
    });
  }
  for (let i = 0; i < 4; i++) {
    const a = complexity.files[rng.int(0, complexity.files.length - 1)];
    const b = complexity.files[rng.int(0, complexity.files.length - 1)];
    if (!a || !b || a.path === b.path) continue;
    add({
      rule: "duplication/duplicate-block",
      severity: "warning",
      categoryId: "duplication",
      title: `Duplicate block of ${rng.int(14, 38)} lines`,
      message: `Nearly identical code also appears in ${b.path}.`,
      path: a.path,
      line: rng.int(10, 120),
    });
  }
  const order: Record<Severity, number> = { critical: 0, serious: 1, warning: 2, info: 3 };
  issues.sort((x, y) => order[x.severity] - order[y.severity] || x.path.localeCompare(y.path));

  // ---- health
  const overShare = over / allFunctions.length;
  const cat = (id: string, label: string, score: number, weight: number, summary: string): HealthCategory => ({
    id,
    label,
    score: Math.round(clamp(score, 5, 99)),
    weight,
    effectiveWeight: weight,
    measured: true,
    formula: "Sample data: this score is generated by the development fixture, not computed from code.",
    inputs: {},
    summary,
  });
  const categories: HealthCategory[] = [
    cat("maintainability", "Maintainability", miWeighted, 0.25, `Average maintainability index ${Math.round(miWeighted)} (LOC-weighted).`),
    cat("complexity", "Complexity", 100 - overShare * 600 - Math.max(0, avgCyc - 4) * 5, 0.25, `${over} of ${allFunctions.length} functions exceed the threshold of ${COMPLEXITY_THRESHOLD}.`),
    cat("dependencies", "Dependencies", 100 - cycles.length * 9 - spec.packages.filter((p) => p.latest && p.latest !== p.version).length * 2, 0.15, `${cycles.length} circular dependency group${cycles.length === 1 ? "" : "s"}; ${spec.packages.filter((p) => p.latest && p.latest !== p.version).length} package${spec.packages.filter((p) => p.latest && p.latest !== p.version).length === 1 ? "" : "s"} behind latest.`),
    cat("architecture", "Architecture", 100 - violations.length * 7, 0.15, `${violations.length} layer rule violation${violations.length === 1 ? "" : "s"}.`),
    cat("duplication", "Duplication", 74 + rng.int(0, 16), 0.1, "Share of duplicated lines across files."),
    cat("documentation", "Documentation", 58 + rng.int(0, 24), 0.1, "Public functions with docstrings or comments."),
  ];
  const score = Math.round(categories.reduce((a, c) => a + (c.score ?? 0) * c.weight, 0));
  const runs = buildRuns(spec, score, { files: files.length, loc: totalLoc, issues: issues.length }, now, rng);
  const trend: TimePoint[] = runs
    .filter((r) => r.status === "succeeded" && r.healthScore !== null)
    .map((r) => ({ at: r.startedAt, value: r.healthScore as number }))
    .reverse();
  const health: CodeHealthReport = {
    repositoryId: spec.id,
    runId,
    analyzedAt,
    score,
    grade: gradeFor(score),
    method: "Sample data: generated by the development fixture.",
    categories,
    issues,
    issuesTotal: issues.length,
    issuesTruncated: false,
    improvements: [],
    toolStatuses: [],
    warnings: [],
    limitations: [FIXTURE_NOTE],
    skippedFiles: [],
    skippedTotal: 0,
    degraded: false,
    trend,
  };

  // ---- overview
  const maxChurn = Math.max(...files.map((f) => f.commits90d * f.cyclomaticMax), 1);
  const hotspots: Hotspot[] = [...files]
    .sort((a, b) => b.commits90d * b.cyclomaticMax - a.commits90d * a.cyclomaticMax)
    .slice(0, 6)
    .map((f) => ({
      path: f.path,
      score: Math.round(((f.commits90d * f.cyclomaticMax) / maxChurn) * 100),
      commits90d: f.commits90d,
      cyclomaticMax: f.cyclomaticMax,
      loc: f.loc,
    }));
  const issuesBySeverity: Record<Severity, number> = { critical: 0, serious: 0, warning: 0, info: 0 };
  for (const i of issues) issuesBySeverity[i.severity] += 1;
  const metrics: OverviewMetrics = {
    loc: totalLoc,
    files: files.length,
    avgCyclomatic: round1(avgCyc),
    maintainabilityIndex: Math.round(miWeighted),
    circularDependencies: cycles.length,
    architectureViolations: violations.length,
    openIssues: issues.length,
  };
  const previousScore = trend.length > 1 ? (trend[trend.length - 2]?.value ?? null) : null;
  const primaryShare = 1 - spec.secondary.reduce((a, [, s]) => a + s, 0);
  const languages: LanguageShare[] = [
    { language: spec.language, loc: totalLoc },
    ...spec.secondary.map(([language, share]) => ({ language, loc: Math.round((totalLoc / primaryShare) * share) })),
  ];
  const overview: Overview = {
    repositoryId: spec.id,
    runId,
    analyzedAt,
    commitSha: runs[0]?.commitSha ?? "",
    branch: "main",
    healthScore: score,
    healthDelta: previousScore === null ? null : score - previousScore,
    metrics,
    previous: {
      loc: Math.round(totalLoc * 0.97),
      files: files.length - 2,
      avgCyclomatic: round1(avgCyc + 0.2),
      maintainabilityIndex: (metrics.maintainabilityIndex ?? 0) - 1,
      circularDependencies: cycles.length,
      architectureViolations: violations.length + 1,
      openIssues: issues.length + 4,
    },
    limitations: [FIXTURE_NOTE],
    degraded: false,
    healthTrend: trend,
    issuesBySeverity,
    languages,
    hotspots,
  };

  return { languages, overview, health, complexity, dependencies, architecture, runs };
}
