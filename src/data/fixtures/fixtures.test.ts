import { createFixtureSource } from "./index";
import { buildDataset } from "./generate";
import { REPO_SPECS } from "./specs";
import { writeFixtureOptions } from "./options";
import { FIXTURE_NOTICE } from "./reportContent";

beforeEach(() => writeFixtureOptions({ latencyMs: 0, failure: "none" }));

describe("dev fixtures", () => {
  it("are deterministic", () => {
    const spec = REPO_SPECS[0]!;
    expect(buildDataset(spec, 1_700_000_000_000)).toEqual(buildDataset(spec, 1_700_000_000_000));
  });

  it("keep every page consistent with the same underlying data", () => {
    const d = buildDataset(REPO_SPECS[0]!, Date.now());
    expect(d.overview.metrics.openIssues).toBe(d.health.issues.length);
    expect(d.overview.metrics.files).toBe(d.complexity.files.length);
    expect(d.overview.metrics.circularDependencies).toBe(d.dependencies.cycles.length);
    expect(d.overview.metrics.architectureViolations).toBe(d.architecture.violations.length);
    expect(d.overview.healthScore).toBe(d.health.score);
    expect(Object.values(d.overview.issuesBySeverity).reduce((a, b) => a + b, 0)).toBe(d.health.issues.length);
    expect(d.complexity.distribution.reduce((a, b) => a + b.count, 0)).toBe(d.complexity.summary.totalFunctions);
  });

  it("only use fictional repositories and expose the fixtures mode", async () => {
    const source = createFixtureSource();
    expect(source.mode).toBe("fixtures");
    const repos = await source.listRepositories();
    expect(repos.length).toBeGreaterThan(2);
    expect(repos.every((r) => r.name.startsWith("northwind/"))).toBe(true);
  });

  it("refuses analysis data for a repository that has never been analyzed", async () => {
    const source = createFixtureSource();
    const pending = (await source.listRepositories()).find((r) => r.status === "never_analyzed")!;
    await expect(source.getOverview(pending.id)).rejects.toMatchObject({ status: 409 });
  });

  it("labels every exported report as sample data", async () => {
    const source = createFixtureSource();
    const repo = (await source.listRepositories()).find((r) => r.status === "analyzed")!;
    const [report] = await source.listReports(repo.id);
    for (const format of ["csv", "json", "markdown"] as const) {
      const { filename, blob } = await source.downloadReport({ ...report!, format });
      expect(filename.startsWith("SAMPLE-")).toBe(true);
      expect(await blob.text()).toContain(FIXTURE_NOTICE);
    }
  });

  it("simulates failures when asked", async () => {
    writeFixtureOptions({ latencyMs: 0, failure: "error" });
    await expect(createFixtureSource().listRepositories()).rejects.toMatchObject({ status: 500 });
    writeFixtureOptions({ latencyMs: 0, failure: "empty" });
    await expect(createFixtureSource().listRepositories()).resolves.toEqual([]);
  });
});
