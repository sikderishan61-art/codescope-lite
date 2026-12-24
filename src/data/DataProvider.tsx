import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { env } from "@/shared/config/env";
import { apiSource } from "./apiSource";
import type { CodeScopeData, DataMode } from "./types";

const MODE_KEY = "codescope.dataMode";

interface DataContextValue {
  source: CodeScopeData;
  mode: DataMode;
  fixturesAllowed: boolean;
  setMode: (mode: DataMode) => void;
}

const DataContext = createContext<DataContextValue | null>(null);

function initialMode(): DataMode {
  if (!env.fixturesAllowed) return "api";
  try {
    const saved = localStorage.getItem(MODE_KEY);
    if (saved === "api" || saved === "fixtures") return saved;
  } catch {
    /* ignore */
  }
  return env.defaultDataSource;
}

let fixtureSource: CodeScopeData | null = null;
async function loadFixtures(): Promise<CodeScopeData> {
  if (!fixtureSource) {
    const { createFixtureSource } = await import("./fixtures");
    fixtureSource = createFixtureSource();
  }
  return fixtureSource;
}

/** Chooses between the real API and labelled dev fixtures, and exposes the active source. */
export function DataProvider({ children, sourceOverride }: { children: ReactNode; sourceOverride?: CodeScopeData }) {
  const [mode, setModeState] = useState<DataMode>(() => sourceOverride?.mode ?? initialMode());
  const [source, setSource] = useState<CodeScopeData | null>(sourceOverride ?? (mode === "api" ? apiSource : null));

  useEffect(() => {
    if (sourceOverride) return;
    let cancelled = false;
    if (mode === "api") {
      setSource(apiSource);
    } else {
      void loadFixtures().then((s) => {
        if (!cancelled) setSource(s);
      });
    }
    return () => {
      cancelled = true;
    };
  }, [mode, sourceOverride]);

  const setMode = useCallback((next: DataMode) => {
    if (next === "fixtures" && !env.fixturesAllowed) return;
    try {
      localStorage.setItem(MODE_KEY, next);
    } catch {
      /* ignore */
    }
    setSource(null);
    setModeState(next);
  }, []);

  const value = useMemo(
    () => (source ? { source, mode, fixturesAllowed: env.fixturesAllowed, setMode } : null),
    [source, mode, setMode],
  );

  if (!value) {
    return (
      <div role="status" className="grid min-h-dvh place-items-center text-sm text-muted">
        Loading…
      </div>
    );
  }
  return <DataContext.Provider value={value}>{children}</DataContext.Provider>;
}

export function useData(): DataContextValue {
  const ctx = useContext(DataContext);
  if (!ctx) throw new Error("useData must be used inside <DataProvider>");
  return ctx;
}
