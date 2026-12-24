/**
 * DEVELOPMENT FIXTURE — NOT REAL ANALYSIS.
 * Fictional repositories used to exercise the UI before the backend produces real results.
 */
import type { ArchitectureLayer, ExternalPackage } from "@/domain/types";

export interface ModuleSpec {
  id: string;
  layerId: string;
  files: number;
  avgLoc: number;
  /** Complexity multiplier; 1 is typical. */
  bias: number;
  description: string;
}

export interface RepoSpec {
  id: string;
  name: string;
  url: string;
  seed: number;
  language: "Python" | "TypeScript";
  secondary: Array<[language: string, share: number]>;
  /** `analyzed` repos get a full dataset and history immediately; others start without one. */
  initial: "analyzed" | "never_analyzed" | "failed";
  modules: ModuleSpec[];
  /** [from, to, importCount] */
  deps: Array<[string, string, number]>;
  packages: ExternalPackage[];
  addedDaysAgo: number;
}

export const LAYERS: ArchitectureLayer[] = [
  { id: "interface", label: "Interface", description: "Entry points: HTTP routes, pages and presentation." },
  { id: "application", label: "Application", description: "Use cases and orchestration of domain logic." },
  { id: "domain", label: "Domain", description: "Business rules with no framework or I/O dependencies." },
  { id: "infrastructure", label: "Infrastructure", description: "Databases, network clients and other adapters." },
  { id: "shared", label: "Shared", description: "Utilities and configuration usable from any layer." },
];

/** Allowed dependency directions between layers (anything else is a violation). */
export const ALLOWED_LAYER_DEPS: ReadonlyArray<readonly [string, string]> = [
  ["interface", "application"],
  ["interface", "domain"],
  ["interface", "shared"],
  ["application", "domain"],
  ["application", "infrastructure"],
  ["application", "shared"],
  ["infrastructure", "domain"],
  ["infrastructure", "shared"],
  ["domain", "shared"],
];

const billing: RepoSpec = {
  id: "repo_billing",
  name: "northwind/billing-service",
  url: "https://github.com/northwind/billing-service",
  seed: 4101,
  language: "Python",
  secondary: [["SQL", 0.06], ["YAML", 0.03]],
  initial: "analyzed",
  addedDaysAgo: 74,
  modules: [
    { id: "api", layerId: "interface", files: 14, avgLoc: 140, bias: 0.9, description: "FastAPI routers and request handling." },
    { id: "schemas", layerId: "interface", files: 12, avgLoc: 70, bias: 0.5, description: "Request and response models." },
    { id: "auth", layerId: "application", files: 6, avgLoc: 120, bias: 1.0, description: "Authentication and API key checks." },
    { id: "services", layerId: "application", files: 18, avgLoc: 230, bias: 1.5, description: "Invoicing, subscription and refund use cases." },
    { id: "workers", layerId: "application", files: 8, avgLoc: 180, bias: 1.2, description: "Background jobs and schedulers." },
    { id: "domain", layerId: "domain", files: 16, avgLoc: 160, bias: 1.1, description: "Invoice, plan and ledger entities." },
    { id: "pricing", layerId: "domain", files: 10, avgLoc: 210, bias: 2.1, description: "Proration, tax and discount rules." },
    { id: "db", layerId: "infrastructure", files: 12, avgLoc: 130, bias: 0.8, description: "SQLAlchemy models and repositories." },
    { id: "integrations", layerId: "infrastructure", files: 10, avgLoc: 190, bias: 1.5, description: "Payment gateway and tax provider clients." },
    { id: "utils", layerId: "shared", files: 9, avgLoc: 90, bias: 0.7, description: "Dates, money and retry helpers." },
    { id: "config", layerId: "shared", files: 4, avgLoc: 60, bias: 0.5, description: "Settings and feature flags." },
  ],
  deps: [
    ["api", "schemas", 14], ["api", "services", 22], ["api", "auth", 6], ["api", "domain", 3], ["api", "config", 4],
    ["services", "domain", 20], ["services", "pricing", 12], ["services", "db", 15], ["services", "integrations", 9],
    ["services", "utils", 8], ["services", "config", 3], ["services", "workers", 2],
    ["workers", "services", 7], ["workers", "integrations", 6], ["workers", "db", 4],
    ["domain", "utils", 6], ["domain", "pricing", 2], ["domain", "db", 2],
    ["pricing", "domain", 9], ["pricing", "utils", 3],
    ["db", "domain", 11], ["db", "config", 3],
    ["integrations", "config", 5], ["integrations", "utils", 4], ["integrations", "services", 3],
    ["auth", "db", 4], ["auth", "config", 2], ["auth", "utils", 2],
  ],
  packages: [
    { name: "fastapi", version: "0.118.0", latest: "0.121.2", scope: "runtime", dependents: 4, license: "MIT" },
    { name: "sqlalchemy", version: "2.0.36", latest: "2.0.36", scope: "runtime", dependents: 3, license: "MIT" },
    { name: "pydantic", version: "2.9.2", latest: "2.12.0", scope: "runtime", dependents: 5, license: "MIT" },
    { name: "httpx", version: "0.27.2", latest: "0.28.1", scope: "runtime", dependents: 2, license: "BSD-3-Clause" },
    { name: "celery", version: "5.4.0", latest: "5.5.2", scope: "runtime", dependents: 1, license: "BSD-3-Clause" },
    { name: "stripe", version: "10.12.0", latest: "13.1.0", scope: "runtime", dependents: 1, license: "MIT" },
    { name: "pytest", version: "8.3.3", latest: "8.4.0", scope: "dev", dependents: 0, license: "MIT" },
    { name: "ruff", version: "0.7.1", latest: "0.14.2", scope: "dev", dependents: 0, license: "MIT" },
  ],
};

const webConsole: RepoSpec = {
  id: "repo_console",
  name: "northwind/web-console",
  url: "https://github.com/northwind/web-console",
  seed: 7202,
  language: "TypeScript",
  secondary: [["CSS", 0.08], ["HTML", 0.02]],
  initial: "analyzed",
  addedDaysAgo: 51,
  modules: [
    { id: "pages", layerId: "interface", files: 24, avgLoc: 150, bias: 0.9, description: "Route-level screens." },
    { id: "components", layerId: "interface", files: 38, avgLoc: 95, bias: 0.8, description: "Reusable UI components." },
    { id: "hooks", layerId: "application", files: 14, avgLoc: 70, bias: 0.9, description: "Data and interaction hooks." },
    { id: "state", layerId: "application", files: 10, avgLoc: 115, bias: 1.2, description: "Client-side stores and selectors." },
    { id: "models", layerId: "domain", files: 12, avgLoc: 80, bias: 0.7, description: "Typed domain models and validators." },
    { id: "api-client", layerId: "infrastructure", files: 9, avgLoc: 120, bias: 1.0, description: "Typed HTTP client and adapters." },
    { id: "lib", layerId: "shared", files: 14, avgLoc: 80, bias: 0.8, description: "Formatting, dates and helpers." },
  ],
  deps: [
    ["pages", "components", 48], ["pages", "hooks", 30], ["pages", "state", 9], ["pages", "models", 12], ["pages", "lib", 15],
    ["components", "hooks", 14], ["components", "lib", 22], ["components", "models", 6],
    ["hooks", "state", 11], ["hooks", "api-client", 16], ["hooks", "models", 10], ["hooks", "lib", 6],
    ["state", "hooks", 3], ["state", "models", 8], ["state", "lib", 4],
    ["api-client", "models", 14], ["api-client", "lib", 5],
    ["models", "lib", 5], ["models", "api-client", 1],
  ],
  packages: [
    { name: "react", version: "19.2.0", latest: "19.3.1", scope: "runtime", dependents: 62, license: "MIT" },
    { name: "react-router", version: "7.8.0", latest: "8.5.5", scope: "runtime", dependents: 24, license: "MIT" },
    { name: "zod", version: "3.23.8", latest: "4.1.0", scope: "runtime", dependents: 12, license: "MIT" },
    { name: "vite", version: "7.1.2", latest: "8.4.4", scope: "dev", dependents: 0, license: "MIT" },
    { name: "vitest", version: "3.2.4", latest: "5.1.2", scope: "dev", dependents: 0, license: "MIT" },
  ],
};

const pipeline: RepoSpec = {
  id: "repo_pipeline",
  name: "northwind/data-pipeline",
  url: "https://github.com/northwind/data-pipeline",
  seed: 9303,
  language: "Python",
  secondary: [["SQL", 0.12]],
  initial: "never_analyzed",
  addedDaysAgo: 1,
  modules: [
    { id: "ingest", layerId: "application", files: 11, avgLoc: 170, bias: 1.3, description: "Source connectors and batch loaders." },
    { id: "transform", layerId: "domain", files: 15, avgLoc: 190, bias: 1.6, description: "Cleaning, joins and aggregation rules." },
    { id: "storage", layerId: "infrastructure", files: 8, avgLoc: 140, bias: 0.9, description: "Warehouse and object-store adapters." },
    { id: "cli", layerId: "interface", files: 5, avgLoc: 90, bias: 0.7, description: "Command-line entry points." },
    { id: "common", layerId: "shared", files: 7, avgLoc: 80, bias: 0.7, description: "Logging, config and retry helpers." },
  ],
  deps: [
    ["cli", "ingest", 6], ["cli", "transform", 4], ["cli", "common", 5],
    ["ingest", "transform", 9], ["ingest", "storage", 12], ["ingest", "common", 8],
    ["transform", "common", 6], ["storage", "common", 5], ["storage", "transform", 3],
  ],
  packages: [
    { name: "pandas", version: "2.2.3", latest: "2.3.3", scope: "runtime", dependents: 9, license: "BSD-3-Clause" },
    { name: "pyarrow", version: "17.0.0", latest: "21.0.0", scope: "runtime", dependents: 3, license: "Apache-2.0" },
  ],
};

const legacy: RepoSpec = {
  id: "repo_legacy",
  name: "northwind/legacy-reports",
  url: "https://github.com/northwind/legacy-reports",
  seed: 1404,
  language: "Python",
  secondary: [],
  initial: "failed",
  addedDaysAgo: 9,
  modules: [{ id: "reports", layerId: "application", files: 6, avgLoc: 200, bias: 1.4, description: "Report generators." }],
  deps: [],
  packages: [],
};

export const REPO_SPECS: RepoSpec[] = [billing, webConsole, pipeline, legacy];
