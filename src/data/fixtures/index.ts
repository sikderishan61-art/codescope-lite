/**
 * DEVELOPMENT FIXTURE — NOT REAL ANALYSIS.
 * In-memory implementation of CodeScopeData over fictional sample repositories. It exists so the
 * UI can be built and reviewed before the backend produces results. The app shows a persistent
 * "Sample data" banner whenever this source is active.
 */
import type { CodeScopeData } from "../types";
import type {
  AnalysisRun,
  NewReportInput,
  NewRepositoryInput,
  Provider,
  ReportSummary,
  Repository,
  WorkspaceSettings,
} from "@/domain/types";
import { ApiError } from "@/shared/api/client";
import { buildDataset, type Dataset } from "./generate";
import { readFixtureOptions } from "./options";
import { renderReport } from "./reportContent";
import { REPO_SPECS, type RepoSpec } from "./specs";
import { createRng } from "./prng";

const DAY = 86_400_000;

const DEFAULT_SETTINGS: WorkspaceSettings = {
  analysis: {
    complexityThreshold: 10,
    excludePatterns: ["**/migrations/**", "**/node_modules/**", "**/*.generated.*"],
    schedule: "weekly",
    analyzeOnPush: false,
  },
  notifications: { regressionAlerts: true, weeklyDigest: false },
};

const STAGES: Array<[string, string]> = [
  ["fetch", "Fetch repository"],
  ["parse", "Parse source files"],
  ["metrics", "Compute complexity metrics"],
  ["graph", "Build dependency graph"],
  ["score", "Score code health"],
];

function hashString(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

function parseRepoUrl(url: string): { name: string; provider: Provider } | null {
  const m = /^https?:\/\/([^/]+)\/([^/\s]+)\/([^/\s#?]+?)(?:\.git)?\/?$/.exec(url.trim());
  if (!m) return null;
  const host = m[1] ?? "";
  const provider: Provider = host.includes("gitlab") ? "gitlab" : host.includes("bitbucket") ? "bitbucket" : "github";
  return { name: `${m[2]}/${m[3]}`, provider };
}

export function createFixtureSource(now: number = Date.now()): CodeScopeData {
  const specs = new Map<string, RepoSpec>(REPO_SPECS.map((s) => [s.id, s]));
  const datasets = new Map<string, Dataset>();
  const reports = new Map<string, ReportSummary[]>();
  const runsFor = new Map<string, AnalysisRun[]>();
  let settings = structuredClone(DEFAULT_SETTINGS);
  let counter = 100;

  const ensureDataset = (id: string): Dataset | null => {
    const existing = datasets.get(id);
    if (existing) return existing;
    const spec = specs.get(id);
    if (!spec) return null;
    const built = buildDataset(spec, now);
    datasets.set(id, built);
    return built;
  };

  const repoFromSpec = (spec: RepoSpec): Repository => {
    const base = {
      id: spec.id,
      name: spec.name,
      provider: "github" as const,
      url: spec.url,
      defaultBranch: "main",
      addedAt: new Date(now - spec.addedDaysAgo * DAY).toISOString(),
    };
    if (spec.initial === "analyzed") {
      const d = ensureDataset(spec.id) as Dataset;
      const latest = d.runs[0];
      return {
        ...base,
        primaryLanguage: spec.language,
        languages: d.languages,
        status: "analyzed",
        lastAnalyzedAt: d.overview.analyzedAt,
        latestRunId: latest?.id ?? null,
        healthScore: d.overview.healthScore,
        fileCount: d.overview.metrics.files,
        loc: d.overview.metrics.loc,
      };
    }
    return {
      ...base,
      primaryLanguage: null,
      languages: [],
      status: spec.initial === "failed" ? "failed" : "never_analyzed",
      lastAnalyzedAt: null,
      latestRunId: null,
      healthScore: null,
      fileCount: null,
      loc: null,
    };
  };

  const repos: Repository[] = REPO_SPECS.map(repoFromSpec);

  // Seed history and a few reports.
  for (const spec of REPO_SPECS) {
    if (spec.initial === "analyzed") {
      const d = ensureDataset(spec.id) as Dataset;
      runsFor.set(spec.id, d.runs);
      reports.set(spec.id, [
        { id: `rep_${spec.id}_1`, repositoryId: spec.id, runId: d.runs[0]?.id ?? "", title: "Executive summary", kind: "executive", format: "markdown", status: "ready", createdAt: new Date(now - 2 * DAY).toISOString(), sizeBytes: 1_240, downloadUrl: null },
        { id: `rep_${spec.id}_2`, repositoryId: spec.id, runId: d.runs[1]?.id ?? "", title: "Complexity by file", kind: "complexity", format: "csv", status: "ready", createdAt: new Date(now - 9 * DAY).toISOString(), sizeBytes: 9_870, downloadUrl: null },
      ]);
    } else if (spec.initial === "failed") {
      runsFor.set(spec.id, [
        {
          id: `run_${spec.id.replace(/^repo_/, "")}_01`, repositoryId: spec.id, status: "failed", trigger: "manual", branch: "main",
          commitSha: createRng(spec.seed).hex(40), startedAt: new Date(now - 3 * DAY).toISOString(),
          finishedAt: new Date(now - 3 * DAY + 61_000).toISOString(), durationMs: 61_000, healthScore: null,
          filesAnalyzed: null, loc: null, issuesFound: null,
          errorMessage: "Analysis timed out after 60s while parsing source files. Narrow the excluded paths or raise the timeout.",
          stages: STAGES.map(([id, label], i) => ({
            id, label, status: i === 0 ? "done" : i === 1 ? "failed" : "skipped",
            durationMs: i === 0 ? 2_400 : i === 1 ? 58_600 : null, detail: i === 1 ? "Timed out" : null,
          })),
          toolStatuses: [], warnings: [], degraded: false, engineVersion: null,
        },
      ]);
    } else {
      runsFor.set(spec.id, []);
    }
  }

  // ------------------------------------------------------------------ plumbing
  const gate = async <T>(produce: () => T, opts?: { signal?: AbortSignal }, kind: "read" | "list" = "read"): Promise<T> => {
    const o = readFixtureOptions();
    await new Promise<void>((resolve, reject) => {
      const t = setTimeout(resolve, o.latencyMs);
      opts?.signal?.addEventListener("abort", () => {
        clearTimeout(t);
        reject(new DOMException("Aborted", "AbortError"));
      });
    });
    if (o.failure === "error") throw new ApiError("Simulated failure (fixture option).", 500);
    if (o.failure === "empty" && kind === "list") return [] as unknown as T;
    return produce();
  };

  const requireRepo = (id: string): Repository => {
    const r = repos.find((x) => x.id === id);
    if (!r) throw new ApiError("Repository not found.", 404);
    return r;
  };
  const requireData = (id: string): Dataset => {
    const r = requireRepo(id);
    if (!r.latestRunId) throw new ApiError("This repository has no completed analysis yet.", 409);
    const d = datasets.get(id) ?? ensureDataset(id);
    if (!d) throw new ApiError("No analysis data.", 404);
    return d;
  };

  const finishRun = (repoId: string, run: AnalysisRun) => {
    const repo = requireRepo(repoId);
    const d = ensureDataset(repoId) as Dataset;
    const finishedAt = new Date().toISOString();
    run.status = "succeeded";
    run.finishedAt = finishedAt;
    run.durationMs = Date.parse(finishedAt) - Date.parse(run.startedAt);
    run.healthScore = d.overview.healthScore;
    run.filesAnalyzed = d.overview.metrics.files;
    run.loc = d.overview.metrics.loc;
    run.issuesFound = d.overview.metrics.openIssues;
    run.stages = run.stages.map((s) => ({ ...s, status: "done" as const }));
    // Re-point the dataset at the newest run.
    for (const part of [d.overview, d.health, d.complexity, d.dependencies, d.architecture]) {
      part.runId = run.id;
      part.analyzedAt = finishedAt;
    }
    const firstRun = (runsFor.get(repoId) ?? []).filter((r) => r.status === "succeeded" && r !== run).length === 0;
    if (firstRun) {
      const point = { at: finishedAt, value: d.overview.healthScore };
      d.overview.healthTrend = [point];
      d.health.trend = [point];
      d.overview.healthDelta = null;
      d.overview.previous = null;
      d.runs = [run];
    }
    Object.assign(repo, {
      status: "analyzed",
      lastAnalyzedAt: finishedAt,
      latestRunId: run.id,
      healthScore: d.overview.healthScore,
      fileCount: d.overview.metrics.files,
      loc: d.overview.metrics.loc,
      primaryLanguage: specs.get(repoId)?.language ?? null,
      languages: d.languages,
    } satisfies Partial<Repository>);
  };

  return {
    mode: "fixtures",

    listRepositories: (o) => gate(() => repos.map((r) => ({ ...r })), o, "list"),

    uploadRepository: () => gate(() => { throw new ApiError("Archive upload is not available with sample data. Switch to the real API to upload a repository.", 422); }),

    addRepository: (input: NewRepositoryInput) =>
      gate(() => {
        const parsed = parseRepoUrl(input.url);
        if (!parsed) throw new ApiError("Enter a repository URL like https://github.com/owner/name.", 422);
        if (repos.some((r) => r.name.toLowerCase() === parsed.name.toLowerCase())) {
          throw new ApiError(`${parsed.name} has already been added.`, 409);
        }
        const id = `repo_custom_${++counter}`;
        const template = REPO_SPECS[2] as RepoSpec;
        const spec: RepoSpec = { ...template, id, name: parsed.name, url: input.url.trim(), seed: hashString(parsed.name), initial: "never_analyzed", addedDaysAgo: 0 };
        specs.set(id, spec);
        const repo: Repository = {
          id, name: parsed.name, provider: parsed.provider, url: spec.url, defaultBranch: input.defaultBranch || "main",
          primaryLanguage: null, languages: [], addedAt: new Date().toISOString(), status: "never_analyzed",
          lastAnalyzedAt: null, latestRunId: null, healthScore: null, fileCount: null, loc: null,
        };
        repos.unshift(repo);
        runsFor.set(id, []);
        reports.set(id, []);
        return { ...repo };
      }),

    removeRepository: (id) =>
      gate(() => {
        const i = repos.findIndex((r) => r.id === id);
        if (i === -1) throw new ApiError("Repository not found.", 404);
        repos.splice(i, 1);
        datasets.delete(id);
        runsFor.delete(id);
        reports.delete(id);
      }),

    startAnalysis: (id) =>
      gate(() => {
        const repo = requireRepo(id);
        if (repo.status === "analyzing") throw new ApiError("An analysis is already running.", 409);
        const run: AnalysisRun = {
          id: `run_${id.replace(/^repo_/, "")}_${++counter}`, repositoryId: id, status: "running", trigger: "manual", branch: repo.defaultBranch,
          commitSha: createRng(counter).hex(40), startedAt: new Date().toISOString(), finishedAt: null, durationMs: null,
          healthScore: null, filesAnalyzed: null, loc: null, issuesFound: null, errorMessage: null,
          stages: STAGES.map(([sid, label], i) => ({ id: sid, label, status: i === 0 ? "running" : "pending", durationMs: null, detail: null })),
          toolStatuses: [], warnings: [], degraded: false, engineVersion: null,
        };
        runsFor.set(id, [run, ...(runsFor.get(id) ?? [])]);
        repo.status = "analyzing";
        let step = 0;
        const timer = setInterval(() => {
          step += 1;
          if (step >= STAGES.length) {
            clearInterval(timer);
            finishRun(id, run);
            return;
          }
          run.stages = run.stages.map((s, i) => ({
            ...s,
            status: i < step ? "done" : i === step ? "running" : "pending",
            durationMs: i < step ? 900 + i * 350 : null,
          }));
        }, 1100);
        return structuredClone(run);
      }),

    listRuns: (id, o) => gate(() => structuredClone(runsFor.get(requireRepo(id).id) ?? []), o, "list"),
    getRun: (id, runId, o) =>
      gate(() => {
        const run = (runsFor.get(id) ?? []).find((r) => r.id === runId);
        if (!run) throw new ApiError("Run not found.", 404);
        return structuredClone(run);
      }, o),

    getOverview: (id, o) => gate(() => requireData(id).overview, o),
    getHealth: (id, o) => gate(() => requireData(id).health, o),
    getComplexity: (id, o) => gate(() => requireData(id).complexity, o),
    getDependencies: (id, o) => gate(() => requireData(id).dependencies, o),
    getArchitecture: (id, o) => gate(() => requireData(id).architecture, o),

    listReports: (id, o) => gate(() => structuredClone(reports.get(requireRepo(id).id) ?? []), o, "list"),
    createReport: (id, input: NewReportInput) =>
      gate(() => {
        requireData(id);
        const titles = { executive: "Executive summary", health: "Code health issues", complexity: "Complexity by file", dependencies: "Dependency edges" } as const;
        const report: ReportSummary = {
          id: `rep_${id}_${++counter}`, repositoryId: id, runId: input.runId, title: titles[input.kind], kind: input.kind,
          format: input.format, status: "generating", createdAt: new Date().toISOString(), sizeBytes: null, downloadUrl: null,
        };
        reports.set(id, [report, ...(reports.get(id) ?? [])]);
        setTimeout(() => {
          report.status = "ready";
          report.sizeBytes = 2_000 + (hashString(report.id) % 9_000);
        }, 1600);
        return { ...report };
      }),
    downloadReport: (report) =>
      gate(() => {
        const repo = requireRepo(report.repositoryId);
        return renderReport(report, repo.name, requireData(report.repositoryId));
      }),

    getSettings: (o) => gate(() => structuredClone(settings), o),
    saveSettings: (next) =>
      gate(() => {
        settings = structuredClone(next);
        return structuredClone(settings);
      }),
  };
}
