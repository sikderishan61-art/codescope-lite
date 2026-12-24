import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { AppProviders, AppRoutes } from "@/app/App";
import { createFixtureSource } from "@/data/fixtures";
import { writeFixtureOptions } from "@/data/fixtures/options";
import type { CodeScopeData } from "@/data/types";
import type { CodeHealthReport } from "@/domain/types";

/** A hand-built report shaped like real backend output: Ruff missing, one category unmeasured. */
const report: CodeHealthReport = {
  repositoryId: "x", runId: "run_1", analyzedAt: "2026-12-21T10:00:00Z", score: 81.5, grade: "B",
  method: "Weighted mean of measured categories.",
  categories: [
    { id: "complexity", label: "Complexity", score: 90, weight: 0.3, effectiveWeight: 0.375, measured: true, summary: "1 of 10 functions exceed cyclomatic complexity 10.", formula: "Mean of banded points.", inputs: { functions: 10, cyclomatic_threshold: 10 } },
    { id: "code-quality", label: "Code quality", score: null, weight: 0.2, effectiveWeight: 0, measured: false, summary: "Not measured: no linting tool ran: ruff missing.", formula: "100 - 2 * weighted findings per KLOC.", inputs: {} },
  ],
  issues: [
    { id: "1", rule: "CS-DUP001", severity: "info", categoryId: "duplication", title: "Duplicated code (textually identical)", message: "Duplicated block of 9 lines also appears in dup_b.py:6-14.", path: "dup_a.py", line: 4, endLine: 12, column: null, tool: "codescope/duplicates", suggestion: "Extract the repeated block into one shared function.", data: { match_kind: "exact_text", semantic_equivalence: "not_assessed", locations: [{ path: "dup_a.py", start_line: 4, end_line: 12 }, { path: "dup_b.py", start_line: 6, end_line: 14 }] } },
  ],
  issuesTotal: 1, issuesTruncated: false,
  improvements: [{ priority: 1, title: "Consolidate 1 duplicated block group(s)", detail: "Largest: 9 code lines in 2 places (textual similarity - review before merging).", rule: "CS-DUP001", categoryId: "duplication", locations: ["dup_a.py:4"] }],
  toolStatuses: [{ name: "ruff", state: "missing", version: null, detail: "The `ruff` executable was not found, so Python linting was NOT performed.", filesChecked: 0, filesNotChecked: 7 }],
  warnings: [], limitations: ["2 JavaScript/TypeScript file(s): complexity covers Python only."], skippedFiles: [], skippedTotal: 0, degraded: true, trend: [],
};

function source(): CodeScopeData {
  return { ...createFixtureSource(), mode: "api", getHealth: () => Promise.resolve(report) };
}

beforeEach(() => {
  localStorage.clear();
  writeFixtureOptions({ latencyMs: 0, failure: "none" });
});

describe("Health page with a degraded real-style analysis", () => {
  it("does not hide a missing tool or an unmeasured category", async () => {
    render(<AppProviders source={source()}><MemoryRouter initialEntries={["/health"]}><AppRoutes /></MemoryRouter></AppProviders>);
    expect(await screen.findByRole("heading", { level: 1, name: "Code health" })).toBeInTheDocument();
    const banner = await screen.findByText("This analysis is incomplete");
    expect(banner.closest("[role=status]")).toHaveTextContent(/ruff.*NOT performed/);
    expect(screen.getByText(/Based on 1 of 2 categories/)).toBeInTheDocument();
    expect(screen.getByText("Excluded from score")).toBeInTheDocument();
    expect(screen.getByText("n/a")).toBeInTheDocument();
    expect(screen.getByText("Not installed")).toBeInTheDocument();
    expect(screen.getByText("2 JavaScript/TypeScript file(s): complexity covers Python only.")).toBeInTheDocument();
  });

  it("shows the formula, suggestions and the textual-only caveat for duplicates", async () => {
    render(<AppProviders source={source()}><MemoryRouter initialEntries={["/health"]}><AppRoutes /></MemoryRouter></AppProviders>);
    await screen.findByText("Suggested improvements");
    expect(screen.getByText("Mean of banded points.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("row", { name: /Duplicated code/ }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Extract the repeated block into one shared function.")).toBeInTheDocument();
    expect(within(dialog).getByText("dup_b.py:6–14")).toBeInTheDocument();
    expect(within(dialog).getByText(/Semantic equivalence: not assessed/i)).toBeInTheDocument();
  });
});
