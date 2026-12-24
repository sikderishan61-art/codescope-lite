import type {
  AnalysisRun,
  ArchitectureReport,
  CodeHealthReport,
  ComplexityReport,
  DependencyGraph,
  NewReportInput,
  NewRepositoryInput,
  Overview,
  ReportSummary,
  Repository,
  WorkspaceSettings,
} from "@/domain/types";

export type DataMode = "api" | "fixtures";

type Opts = { signal?: AbortSignal };

/**
 * Everything the UI needs from a backend. Screens depend on this interface only, so swapping the
 * real API for fixtures (or vice versa) never touches a page component.
 */
export interface CodeScopeData {
  readonly mode: DataMode;

  listRepositories(opts?: Opts): Promise<Repository[]>;
  addRepository(input: NewRepositoryInput): Promise<Repository>;
  /** Upload a source archive (.zip, .tar.gz, ...). It is extracted and read, never executed. */
  uploadRepository(file: File): Promise<Repository>;
  removeRepository(repositoryId: string): Promise<void>;

  startAnalysis(repositoryId: string): Promise<AnalysisRun>;
  listRuns(repositoryId: string, opts?: Opts): Promise<AnalysisRun[]>;
  getRun(repositoryId: string, runId: string, opts?: Opts): Promise<AnalysisRun>;

  getOverview(repositoryId: string, opts?: Opts): Promise<Overview>;
  getHealth(repositoryId: string, opts?: Opts): Promise<CodeHealthReport>;
  getComplexity(repositoryId: string, opts?: Opts): Promise<ComplexityReport>;
  getDependencies(repositoryId: string, opts?: Opts): Promise<DependencyGraph>;
  getArchitecture(repositoryId: string, opts?: Opts): Promise<ArchitectureReport>;

  listReports(repositoryId: string, opts?: Opts): Promise<ReportSummary[]>;
  createReport(repositoryId: string, input: NewReportInput): Promise<ReportSummary>;
  /** Resolve a downloadable file for a report. */
  downloadReport(report: ReportSummary): Promise<{ filename: string; blob: Blob }>;

  getSettings(opts?: Opts): Promise<WorkspaceSettings>;
  saveSettings(settings: WorkspaceSettings): Promise<WorkspaceSettings>;
}
