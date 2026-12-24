/**
 * Domain model used by every Phase 2 screen.
 *
 * These interfaces are the *proposed* backend contract. The Phase 1 backend does not serve them
 * yet (see docs/api-contract.md); the API adapter in `data/apiSource.ts` already targets them, and
 * dev fixtures in `data/fixtures/` implement them for UI development only.
 * All timestamps are ISO-8601 strings in UTC.
 */

export type Severity = "critical" | "serious" | "warning" | "info";
export type Provider = "github" | "gitlab" | "bitbucket" | "local";

/* ---------------------------------------------------------------- repositories */

export type RepositoryStatus = "never_analyzed" | "analyzing" | "analyzed" | "failed";

export interface LanguageShare {
  language: string;
  loc: number;
}

export interface Repository {
  id: string;
  /** `owner/name` */
  name: string;
  provider: Provider;
  url: string;
  /** Null when the source has no known branch (uploads, folders without git). */
  defaultBranch: string | null;
  primaryLanguage: string | null;
  languages: LanguageShare[];
  addedAt: string;
  status: RepositoryStatus;
  lastAnalyzedAt: string | null;
  latestRunId: string | null;
  healthScore: number | null;
  fileCount: number | null;
  loc: number | null;
}

export interface NewRepositoryInput {
  /** Remote URL (fixtures only) or, against the real backend, an absolute local directory path. */
  url: string;
  defaultBranch: string | null;
}

/* ---------------------------------------------------------------- analysis runs */

export type RunStatus = "queued" | "running" | "succeeded" | "failed" | "cancelled";
export type RunTrigger = "manual" | "schedule" | "push" | "api";
export type StageStatus = "pending" | "running" | "done" | "failed" | "skipped";

export interface AnalysisStage {
  id: string;
  label: string;
  status: StageStatus;
  durationMs: number | null;
  detail: string | null;
}

export type ToolState = "ok" | "partial" | "missing" | "failed" | "disabled" | "not_applicable";

/** Outcome of an analyzer tool (Ruff, ESLint). A tool that did not run is never reported as ok. */
export interface ToolStatus {
  name: string;
  state: ToolState;
  version: string | null;
  detail: string | null;
  filesChecked: number;
  filesNotChecked: number;
}

export interface AnalysisRun {
  id: string;
  repositoryId: string;
  status: RunStatus;
  trigger: RunTrigger;
  branch: string | null;
  commitSha: string | null;
  startedAt: string;
  finishedAt: string | null;
  durationMs: number | null;
  healthScore: number | null;
  filesAnalyzed: number | null;
  loc: number | null;
  issuesFound: number | null;
  errorMessage: string | null;
  stages: AnalysisStage[];
  toolStatuses: ToolStatus[];
  warnings: string[];
  /** True when a tool was missing/failed or a score category could not be measured. */
  degraded: boolean;
  engineVersion: string | null;
}

/* ---------------------------------------------------------------- overview & health */

export interface TimePoint {
  /** ISO date-time of the run that produced the value. */
  at: string;
  value: number;
}

/** `null` means "not measured" (for example complexity of a JavaScript-only repository). */
export interface OverviewMetrics {
  loc: number;
  files: number;
  avgCyclomatic: number | null;
  maintainabilityIndex: number | null;
  circularDependencies: number | null;
  architectureViolations: number | null;
  openIssues: number;
}

export interface Overview {
  repositoryId: string;
  runId: string;
  analyzedAt: string;
  commitSha: string | null;
  branch: string | null;
  healthScore: number;
  /** Change versus the previous successful run; null when there is no previous run. */
  healthDelta: number | null;
  metrics: OverviewMetrics;
  /** Per-metric previous-run values, used for deltas. */
  previous: Partial<OverviewMetrics> | null;
  healthTrend: TimePoint[];
  issuesBySeverity: Record<Severity, number>;
  languages: LanguageShare[];
  /** Null when churn data was not collected (hotspots need git history). */
  hotspots: Hotspot[] | null;
  /** Plain-language notes on what this analysis did not measure. */
  limitations: string[];
  degraded: boolean;
}

export interface Hotspot {
  path: string;
  /** Churn (commits in last 90 days) x complexity, normalised 0-100. */
  score: number;
  commits90d: number;
  cyclomaticMax: number;
  loc: number;
}

export interface HealthCategory {
  id: string;
  label: string;
  /** 0-100, higher is healthier; null when the category could not be measured. */
  score: number | null;
  /** Nominal share of the overall score, 0-1. */
  weight: number;
  /** Share actually used after redistributing the weight of unmeasured categories. */
  effectiveWeight: number;
  measured: boolean;
  summary: string;
  /** Plain-text formula that turns `inputs` into `score`. */
  formula: string;
  inputs: Record<string, unknown>;
}

export interface HealthIssue {
  id: string;
  rule: string;
  severity: Severity;
  categoryId: string;
  title: string;
  message: string;
  path: string;
  line: number | null;
  endLine: number | null;
  column: number | null;
  /** Tool that produced the finding, for example `ruff`, `eslint`, `codescope/radon`. */
  tool: string;
  suggestion: string | null;
  /** Rule-specific details (for duplicates: all locations and `semantic_equivalence`). */
  data: Record<string, unknown>;
}

export interface Improvement {
  priority: number;
  title: string;
  detail: string;
  rule: string | null;
  categoryId: string;
  locations: string[];
}

export interface SkippedFile {
  path: string;
  reason: string;
}

export interface CodeHealthReport {
  repositoryId: string;
  runId: string;
  analyzedAt: string;
  score: number;
  grade: "A" | "B" | "C" | "D" | "F";
  /** How the score is derived (documented in docs/analysis-engine.md). */
  method: string;
  categories: HealthCategory[];
  /** Most severe first; capped by the backend, see `issuesTotal`. */
  issues: HealthIssue[];
  issuesTotal: number;
  issuesTruncated: boolean;
  improvements: Improvement[];
  toolStatuses: ToolStatus[];
  warnings: string[];
  limitations: string[];
  skippedFiles: SkippedFile[];
  skippedTotal: number;
  degraded: boolean;
  trend: TimePoint[];
}

/* ---------------------------------------------------------------- complexity */

export interface FunctionComplexity {
  /** Qualified name, e.g. `Class.method`. */
  name: string;
  kind: "function" | "method";
  line: number;
  endLine: number;
  loc: number;
  params: number;
  cyclomatic: number;
  /** Radon rank A-F. */
  rank: string;
  cognitive: number;
  maxNesting: number;
}

export interface FileComplexity {
  path: string;
  module: string;
  language: string;
  loc: number;
  functionCount: number;
  cyclomaticMax: number;
  cyclomaticAvg: number;
  cognitiveTotal: number;
  /** Radon maintainability index, 0-100, higher is better. */
  maintainabilityIndex: number | null;
  maintainabilityRank: string | null;
  /** Null when git churn was not collected. */
  commits90d: number | null;
  functions: FunctionComplexity[];
}

export interface DistributionBucket {
  label: string;
  /** Inclusive lower bound of the bucket (cyclomatic complexity). */
  min: number;
  /** Inclusive upper bound; null for the open-ended last bucket. */
  max: number | null;
  count: number;
}

export interface ClassComplexity {
  path: string;
  name: string;
  line: number;
  loc: number;
  methods: number;
  cyclomatic: number;
}

export interface ComplexityReport {
  repositoryId: string;
  runId: string;
  analyzedAt: string;
  /** Cyclomatic complexity above which a function is flagged. */
  threshold: number;
  cognitiveThreshold: number;
  summary: {
    avgCyclomatic: number;
    p90Cyclomatic: number;
    maxCyclomatic: number;
    avgCognitive: number;
    functionsOverThreshold: number;
    totalFunctions: number;
  };
  distribution: DistributionBucket[];
  files: FileComplexity[];
  filesTotal: number;
  truncated: boolean;
  classes: ClassComplexity[];
  limitations: string[];
}

/* ---------------------------------------------------------------- dependencies */

export interface DependencyNode {
  id: string;
  label: string;
  kind: "module" | "external";
  loc: number;
  files: number;
  layerId: string | null;
}

export interface DependencyEdge {
  source: string;
  target: string;
  /** Number of import statements that make up this edge. */
  weight: number;
}

export interface ExternalPackage {
  name: string;
  version: string;
  latest: string | null;
  scope: "runtime" | "dev";
  dependents: number;
  license: string | null;
}

export interface DependencyGraph {
  repositoryId: string;
  runId: string;
  analyzedAt: string;
  nodes: DependencyNode[];
  edges: DependencyEdge[];
  /** Strongly connected groups of node ids with more than one member. */
  cycles: string[][];
  packages: ExternalPackage[];
}

/* ---------------------------------------------------------------- architecture */

export interface ArchitectureLayer {
  id: string;
  label: string;
  description: string;
}

export interface ArchitectureModule {
  id: string;
  label: string;
  layerId: string;
  loc: number;
  files: number;
  healthScore: number;
  description: string;
}

export interface ArchitectureRule {
  id: string;
  fromLayerId: string;
  toLayerId: string;
  allowed: boolean;
}

export interface ArchitectureViolation {
  id: string;
  ruleId: string;
  fromModuleId: string;
  toModuleId: string;
  importCount: number;
  examples: string[];
}

export interface ArchitectureReport {
  repositoryId: string;
  runId: string;
  analyzedAt: string;
  layers: ArchitectureLayer[];
  modules: ArchitectureModule[];
  edges: DependencyEdge[];
  rules: ArchitectureRule[];
  violations: ArchitectureViolation[];
}

/* ---------------------------------------------------------------- reports */

export type ReportKind = "executive" | "health" | "complexity" | "dependencies";
export type ReportFormat = "markdown" | "csv" | "json";
export type ReportStatus = "ready" | "generating" | "failed";

export interface ReportSummary {
  id: string;
  repositoryId: string;
  runId: string;
  title: string;
  kind: ReportKind;
  format: ReportFormat;
  status: ReportStatus;
  createdAt: string;
  sizeBytes: number | null;
  /** Absolute or API-relative URL to download from. Null for in-browser fixture reports. */
  downloadUrl: string | null;
}

export interface NewReportInput {
  kind: ReportKind;
  format: ReportFormat;
  runId: string;
}

/* ---------------------------------------------------------------- settings */

export type AnalysisSchedule = "off" | "daily" | "weekly";

export interface WorkspaceSettings {
  analysis: {
    complexityThreshold: number;
    excludePatterns: string[];
    schedule: AnalysisSchedule;
    analyzeOnPush: boolean;
  };
  notifications: {
    regressionAlerts: boolean;
    weeklyDigest: boolean;
  };
}
