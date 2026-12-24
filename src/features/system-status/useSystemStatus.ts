import { useCallback, useEffect, useState } from "react";
import type { Liveness, Readiness } from "@/shared/api/types";
import { fetchLiveness, fetchReadiness } from "./api";

export type SystemStatus =
  | { phase: "loading" }
  | { phase: "error"; message: string }
  | { phase: "ready"; liveness: Liveness; readiness: Readiness };

export function useSystemStatus(): { status: SystemStatus; refresh: () => void } {
  const [status, setStatus] = useState<SystemStatus>({ phase: "loading" });
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setStatus({ phase: "loading" });
    Promise.all([fetchLiveness(controller.signal), fetchReadiness(controller.signal)])
      .then(([liveness, readiness]) => setStatus({ phase: "ready", liveness, readiness }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setStatus({
          phase: "error",
          message: error instanceof Error ? error.message : "Unexpected error.",
        });
      });
    return () => controller.abort();
  }, [tick]);

  const refresh = useCallback(() => setTick((n) => n + 1), []);
  return { status, refresh };
}
