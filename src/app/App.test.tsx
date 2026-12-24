import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { AppProviders, AppRoutes } from "./App";
import { createFixtureSource } from "@/data/fixtures";
import { writeFixtureOptions } from "@/data/fixtures/options";
import { apiSource } from "@/data/apiSource";
import type { CodeScopeData } from "@/data/types";

function renderApp(source: CodeScopeData, path = "/") {
  return render(
    <AppProviders source={source}>
      <MemoryRouter initialEntries={[path]}><AppRoutes /></MemoryRouter>
    </AppProviders>,
  );
}

beforeEach(() => {
  localStorage.clear();
  writeFixtureOptions({ latencyMs: 0, failure: "none" });
});
afterEach(() => vi.unstubAllGlobals());

describe("app shell with fixtures", () => {
  it("shows the sample-data banner and navigates to every page from the sidebar", async () => {
    renderApp(createFixtureSource());
    expect(await screen.findByRole("heading", { level: 1, name: "Overview" })).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent(/not a real analysis/i);

    const nav = screen.getByRole("navigation", { name: "Primary" });
    const pages: Array<[string, string]> = [
      ["Repositories", "Repositories"], ["Analysis", "Analysis"], ["Code health", "Code health"], ["Complexity", "Complexity"],
      ["Dependencies", "Dependencies"], ["Architecture", "Architecture"], ["History", "History"], ["Reports", "Reports"],
    ];
    for (const [link, heading] of pages) {
      await userEvent.click(within(nav).getByRole("link", { name: link }));
      expect(await screen.findByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
      expect(within(nav).getByRole("link", { name: link })).toHaveAttribute("aria-current", "page");
    }
    await userEvent.click(screen.getAllByRole("link", { name: "Settings" })[0]!);
    expect(await screen.findByRole("heading", { level: 1, name: "Settings" })).toBeInTheDocument();
  });

  it("scopes pages to the selected repository and shows an empty state for one never analyzed", async () => {
    renderApp(createFixtureSource(), "/health");
    await screen.findByRole("heading", { level: 1, name: "Code health" });
    // jsdom has no CSS, so both the desktop and the mobile copy of the selector are in the DOM.
    await userEvent.click((await screen.findAllByRole("button", { name: /Change repository/ }))[0]!);
    await userEvent.click(screen.getByRole("option", { name: /data-pipeline/ }));
    expect(await screen.findByText("No analysis yet")).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toHaveTextContent("northwind/data-pipeline");
  });

  it("shows an error state with retry when requests fail", async () => {
    writeFixtureOptions({ latencyMs: 0, failure: "error" });
    renderApp(createFixtureSource(), "/repositories");
    expect(await screen.findByRole("alert")).toHaveTextContent(/backend reported an error/i);
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("shows a 404 page for unknown routes", async () => {
    renderApp(createFixtureSource(), "/nope");
    expect(await screen.findByText("Page not found", { selector: "h3" })).toBeInTheDocument();
  });
});

describe("app shell against the real API adapter", () => {
  it("never shows sample data; a backend without repository endpoints yields an honest error state", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(new Response(JSON.stringify({ detail: "Not Found" }), { status: 404 }))));
    renderApp(apiSource, "/");
    expect(await screen.findByText("Not available from this backend yet")).toBeInTheDocument();
    expect(screen.queryByRole("note")).not.toBeInTheDocument();
    expect(screen.queryByText(/northwind/)).not.toBeInTheDocument();
  });

  it("shows the add-repository empty state when the backend returns an empty list", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(new Response("[]"))));
    renderApp(apiSource, "/");
    await waitFor(() => expect(screen.getByText("Add your first repository")).toBeInTheDocument());
  });
});
