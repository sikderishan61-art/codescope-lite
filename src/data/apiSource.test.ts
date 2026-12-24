import { apiSource } from "./apiSource";

afterEach(() => vi.unstubAllGlobals());
const stub = (body: unknown, status = 200) => vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify(body), { status }))));

describe("apiSource", () => {
  it("calls the documented endpoints", async () => {
    stub([]);
    await apiSource.listRepositories();
    await apiSource.getOverview("a/b c");
    await apiSource.listRuns("r1");
    const urls = vi.mocked(fetch).mock.calls.map((c) => c[0]);
    expect(urls).toEqual(["/api/v1/repositories", "/api/v1/repositories/a%2Fb%20c/overview", "/api/v1/repositories/r1/analyses"]);
  });

  it("sends JSON bodies for writes", async () => {
    stub({ id: "x" });
    await apiSource.addRepository({ url: "https://github.com/o/n", defaultBranch: "main" });
    const [url, init] = vi.mocked(fetch).mock.calls[0]!;
    expect(url).toBe("/api/v1/repositories");
    expect(init).toMatchObject({ method: "POST", body: JSON.stringify({ url: "https://github.com/o/n", defaultBranch: "main" }) });
  });

  it("surfaces a missing endpoint as a 404 ApiError instead of inventing data", async () => {
    stub({ detail: "Not Found" }, 404);
    await expect(apiSource.listRepositories()).rejects.toMatchObject({ status: 404 });
  });
});

describe("apiSource error details and uploads", () => {
  it("shows the backend's own explanation instead of a bare status code", async () => {
    stub({ detail: "Remote repositories cannot be fetched yet. Upload an archive." }, 422);
    await expect(apiSource.addRepository({ url: "https://github.com/o/n", defaultBranch: null })).rejects.toMatchObject({
      status: 422,
      message: "Remote repositories cannot be fetched yet. Upload an archive.",
    });
  });

  it("joins FastAPI validation messages and falls back to the status for non-JSON bodies", async () => {
    stub({ detail: [{ msg: "Input should be greater than or equal to 1" }, { msg: "Field required" }] }, 422);
    await expect(apiSource.saveSettings({} as never)).rejects.toMatchObject({ message: "Input should be greater than or equal to 1; Field required" });
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(new Response("<html>bad gateway</html>", { status: 502 }))));
    await expect(apiSource.listRepositories()).rejects.toMatchObject({ status: 502, message: "API responded with status 502." });
  });

  it("uploads the raw archive body with the file name", async () => {
    stub({ id: "repo_1" }, 201);
    const file = new File(["zip-bytes"], "my app.zip", { type: "application/zip" });
    await apiSource.uploadRepository(file);
    const [url, init] = vi.mocked(fetch).mock.calls[0]!;
    expect(url).toBe("/api/v1/repositories/upload?name=my%20app.zip");
    expect(init).toMatchObject({ method: "POST", body: file });
    expect((init as RequestInit).headers).toMatchObject({ "Content-Type": "application/zip" });
  });
});
