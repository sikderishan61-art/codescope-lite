import { getJson } from "@/shared/api/client";
import type { Liveness, Readiness } from "@/shared/api/types";

export const fetchLiveness = (signal?: AbortSignal) =>
  getJson<Liveness>("/health", signal ? { signal } : {});

/** Readiness answers 503 with a full component report when something is down; keep that body. */
export const fetchReadiness = (signal?: AbortSignal) =>
  getJson<Readiness>("/health/ready", {
    acceptStatuses: [503],
    ...(signal ? { signal } : {}),
  });
