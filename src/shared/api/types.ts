/** Mirrors backend/app/schemas/health.py */
export type CheckStatus = "ok" | "error";

export interface Liveness {
  status: "ok";
  service: string;
  version: string;
  environment: string;
}

export interface ComponentStatus {
  status: CheckStatus;
  detail: string | null;
}

export interface Readiness {
  status: CheckStatus;
  version: string;
  components: Record<string, ComponentStatus>;
}
