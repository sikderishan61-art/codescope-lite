import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { Repository } from "@/domain/types";
import { useResource, type Resource } from "@/shared/hooks/useResource";
import { useData } from "./DataProvider";

const SELECTED_KEY = "codescope.selectedRepo";

interface RepositoryContextValue {
  /** Repository list resource (loading / error / success). */
  list: Resource<Repository[]>;
  repositories: Repository[];
  selected: Repository | null;
  select: (id: string) => void;
  reload: () => void;
}

const RepositoryContext = createContext<RepositoryContextValue | null>(null);

/** Holds the repository list and the currently selected repository shared by every page. */
export function RepositoryProvider({ children }: { children: ReactNode }) {
  const { source, mode } = useData();
  const list = useResource((signal) => source.listRepositories({ signal }), [source]);
  const [selectedId, setSelectedId] = useState<string | null>(() => {
    try {
      return localStorage.getItem(`${SELECTED_KEY}.${mode}`);
    } catch {
      return null;
    }
  });

  const repositories = list.status === "success" ? list.data : [];
  const selected = repositories.find((r) => r.id === selectedId) ?? repositories[0] ?? null;

  useEffect(() => {
    if (list.status !== "success") return;
    // If a selected repository disappeared (e.g. removed), fall back to the first one.
    if (selectedId && !repositories.some((r) => r.id === selectedId)) setSelectedId(null);
  }, [list.status, repositories, selectedId]);

  const select = useCallback(
    (id: string) => {
      setSelectedId(id);
      try {
        localStorage.setItem(`${SELECTED_KEY}.${mode}`, id);
      } catch {
        /* ignore */
      }
    },
    [mode],
  );

  const value = useMemo(
    () => ({ list, repositories, selected, select, reload: list.reload }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [list.status, list.status === "success" ? list.data : null, list.refreshing, selected, select],
  );
  return <RepositoryContext.Provider value={value}>{children}</RepositoryContext.Provider>;
}

export function useRepositories(): RepositoryContextValue {
  const ctx = useContext(RepositoryContext);
  if (!ctx) throw new Error("useRepositories must be used inside <RepositoryProvider>");
  return ctx;
}
