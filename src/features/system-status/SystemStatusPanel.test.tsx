import { render, screen } from "@testing-library/react";
import { SystemStatusPanel } from "./SystemStatusPanel";

describe("SystemStatusPanel", () => {
  it("shows a loading message", () => {
    render(<SystemStatusPanel status={{ phase: "loading" }} onRefresh={() => {}} />);
    expect(screen.getByRole("status")).toHaveTextContent("Checking the backend");
  });

  it("explains how to start the backend on error", () => {
    render(
      <SystemStatusPanel
        status={{ phase: "error", message: "Cannot reach the CodeScope API." }}
        onRefresh={() => {}}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Backend unreachable");
  });

  it("lists each component when ready", () => {
    render(
      <SystemStatusPanel
        onRefresh={() => {}}
        status={{
          phase: "ready",
          liveness: { status: "ok", service: "CodeScope", version: "0.1.0", environment: "test" },
          readiness: {
            status: "ok",
            version: "0.1.0",
            components: {
              database: { status: "ok", detail: null },
              analyzer: { status: "ok", detail: "codescope-analyzer 0.1.0" },
            },
          },
        }}
      />,
    );
    expect(screen.getByText("CodeScope 0.1.0")).toBeInTheDocument();
    expect(screen.getByText("codescope-analyzer 0.1.0")).toBeInTheDocument();
    expect(screen.getByText("Database")).toBeInTheDocument();
  });
});
