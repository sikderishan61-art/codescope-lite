import { useCallback, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import type { Repository } from "@/domain/types";
import { useData } from "@/data/DataProvider";
import { useRepositories } from "@/data/RepositoryContext";
import { describeError } from "@/shared/lib/errors";
import { useToast } from "@/shared/ui/Toast";

/** Start an analysis for a repository, report the outcome, and refresh repository state. */
export function useStartAnalysis() {
  const { source } = useData();
  const { reload, select } = useRepositories();
  const { notify } = useToast();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [starting, setStarting] = useState(false);

  const start = useCallback(
    async (repo: Repository) => {
      setStarting(true);
      try {
        await source.startAnalysis(repo.id);
        select(repo.id);
        reload();
        notify(`Analysis started for ${repo.name}.`);
        if (pathname !== "/analysis") navigate("/analysis");
      } catch (error) {
        const d = describeError(error);
        notify(`${d.title}. ${d.message}`, "error");
      } finally {
        setStarting(false);
      }
    },
    [source, reload, select, notify, navigate, pathname],
  );
  return { start, starting };
}
