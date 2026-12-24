import { formatBytes, formatDuration, formatRelative, gradeFor, scoreTone, truncateMiddle } from "./format";
import { describeError } from "./errors";
import { ApiError } from "@/shared/api/client";

describe("format", () => {
  it("formats durations and bytes", () => {
    expect(formatDuration(450)).toBe("450 ms");
    expect(formatDuration(61_000)).toBe("1m 1s");
    expect(formatDuration(null)).toBe("—");
    expect(formatBytes(2048)).toBe("2.0 KB");
  });
  it("maps scores to tones and grades at the boundaries", () => {
    expect(scoreTone(80)).toBe("good");
    expect(scoreTone(79)).toBe("warn");
    expect(scoreTone(49)).toBe("critical");
    expect(gradeFor(90)).toBe("A");
    expect(gradeFor(64)).toBe("D");
  });
  it("formats relative time and truncates paths in the middle", () => {
    const now = Date.parse("2026-01-10T12:00:00Z");
    expect(formatRelative("2026-01-08T12:00:00Z", now)).toBe("2 days ago");
    expect(formatRelative(null)).toBe("Never");
    const t = truncateMiddle("src/very/long/path/to/some/deeply/nested/file_name.py", 30);
    expect(t).toHaveLength(30);
    expect(t.endsWith("file_name.py")).toBe(true);
  });
});

describe("describeError", () => {
  it("explains an unreachable backend, a missing endpoint and server errors differently", () => {
    expect(describeError(new ApiError("x", null)).title).toMatch(/reach the backend/);
    expect(describeError(new ApiError("x", 404)).title).toMatch(/Not available/);
    expect(describeError(new ApiError("boom", 500)).hint).toBeDefined();
    expect(describeError(new Error("plain")).message).toBe("plain");
  });
});
