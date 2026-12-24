/** Typed access to build-time environment variables. */
const dataSource = import.meta.env.VITE_DATA_SOURCE === "fixtures" ? "fixtures" : "api";

export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/+$/, ""),
  /** Which data source the app starts with. `api` talks to the backend; `fixtures` uses labelled sample data. */
  defaultDataSource: dataSource,
  /** Fixtures may be switched on at runtime only in dev builds or when explicitly requested. */
  fixturesAllowed: import.meta.env.DEV || dataSource === "fixtures",
} as const;
