/** Developer-only switches for exercising loading, empty and error states against fixtures. */
export type FixtureFailure = "none" | "error" | "empty";

export interface FixtureOptions {
  latencyMs: number;
  failure: FixtureFailure;
}

const KEY = "codescope.fixtureOptions";
export const DEFAULT_FIXTURE_OPTIONS: FixtureOptions = { latencyMs: 450, failure: "none" };

export function readFixtureOptions(): FixtureOptions {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return DEFAULT_FIXTURE_OPTIONS;
    const parsed = JSON.parse(raw) as Partial<FixtureOptions>;
    return {
      latencyMs: typeof parsed.latencyMs === "number" ? parsed.latencyMs : DEFAULT_FIXTURE_OPTIONS.latencyMs,
      failure: parsed.failure === "error" || parsed.failure === "empty" ? parsed.failure : "none",
    };
  } catch {
    return DEFAULT_FIXTURE_OPTIONS;
  }
}

export function writeFixtureOptions(options: FixtureOptions): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(options));
  } catch {
    /* storage unavailable: options simply don't persist */
  }
}
