import { env } from "@/shared/config/env";
import { ApiError, getJson, requestJson, toApiError } from "@/shared/api/client";
import type { CodeScopeData } from "./types";
import type {
  AnalysisRun,
  ArchitectureReport,
  CodeHealthReport,
  ComplexityReport,
  DependencyGraph,
  Overview,
  ReportSummary,
  Repository,
  WorkspaceSettings,
} from "@/domain/types";

const repo = (id: string) => `/repositories/${encodeURIComponent(id)}`;

/** Real backend adapter. Endpoint shapes are documented in docs/api-contract.md. */
export const apiSource: CodeScopeData = {
  mode: "api",

  listRepositories: (o) => getJson<Repository[]>("/repositories", o),
  addRepository: (input) => requestJson<Repository>("POST", "/repositories", { body: input }),
  async uploadRepository(file) {
    let response: Response;
    try {
      response = await fetch(`${env.apiBaseUrl}/repositories/upload?name=${encodeURIComponent(file.name)}`, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": file.type || "application/octet-stream" },
        body: file,
      });
    } catch {
      throw new ApiError("Cannot reach the CodeScope API.");
    }
    if (!response.ok) throw await toApiError(response);
    return (await response.json()) as Repository;
  },
  removeRepository: (id) => requestJson<void>("DELETE", repo(id)),

  startAnalysis: (id) => requestJson<AnalysisRun>("POST", `${repo(id)}/analyses`),
  listRuns: (id, o) => getJson<AnalysisRun[]>(`${repo(id)}/analyses`, o),
  getRun: (id, runId, o) =>
    getJson<AnalysisRun>(`${repo(id)}/analyses/${encodeURIComponent(runId)}`, o),

  getOverview: (id, o) => getJson<Overview>(`${repo(id)}/overview`, o),
  getHealth: (id, o) => getJson<CodeHealthReport>(`${repo(id)}/health`, o),
  getComplexity: (id, o) => getJson<ComplexityReport>(`${repo(id)}/complexity`, o),
  getDependencies: (id, o) => getJson<DependencyGraph>(`${repo(id)}/dependencies`, o),
  getArchitecture: (id, o) => getJson<ArchitectureReport>(`${repo(id)}/architecture`, o),

  listReports: (id, o) => getJson<ReportSummary[]>(`${repo(id)}/reports`, o),
  createReport: (id, input) =>
    requestJson<ReportSummary>("POST", `${repo(id)}/reports`, { body: input }),
  async downloadReport(report) {
    if (!report.downloadUrl) throw new ApiError("This report has no download URL.");
    const url = /^https?:\/\//.test(report.downloadUrl)
      ? report.downloadUrl
      : `${env.apiBaseUrl}${report.downloadUrl}`;
    let response: Response;
    try {
      response = await fetch(url);
    } catch {
      throw new ApiError("Cannot reach the CodeScope API.");
    }
    if (!response.ok) throw new ApiError(`Download failed with status ${response.status}.`, response.status);
    return { filename: `${report.title}.${report.format === "markdown" ? "md" : report.format}`, blob: await response.blob() };
  },

  getSettings: (o) => getJson<WorkspaceSettings>("/settings", o),
  saveSettings: (s) => requestJson<WorkspaceSettings>("PUT", "/settings", { body: s }),
};
