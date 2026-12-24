import type { ReactNode } from "react";
import { FolderPlus, History, Play } from "lucide-react";
import type { Repository } from "@/domain/types";
import { useData } from "@/data/DataProvider";
import type { CodeScopeData } from "@/data/types";
import { useRepositories } from "@/data/RepositoryContext";
import { useResource, type Resource } from "@/shared/hooks/useResource";
import { LinkButton } from "@/shared/ui/Button";
import { Card } from "@/shared/ui/Card";
import { EmptyState, ErrorState, LoadingBlock } from "@/shared/ui/states";
import { useStartAnalysis } from "@/features/analysis/useStartAnalysis";
import { Button } from "@/shared/ui/Button";

interface RepoDataProps<T> {
  /** Fetch the page's data for the selected repository. */
  load: (source: CodeScopeData, repo: Repository, signal: AbortSignal) => Promise<T>;
  /** Placeholder shown while data loads; defaults to generic skeleton rows. */
  skeleton?: ReactNode;
  children: (data: T, repo: Repository, resource: Resource<T>) => ReactNode;
}

/** Handles repositories loading / failing / none selected, then renders `children(selected)`. */
export function RepoGate({ skeleton, children }: { skeleton?: ReactNode; children: (repo: Repository) => ReactNode }) {
  const { list, selected } = useRepositories();
  if (list.status === "loading") return <>{skeleton ?? <LoadingBlock label="Loading repositories" rows={4} />}</>;
  if (list.status === "error") return <Card><ErrorState error={list.error} onRetry={list.reload} /></Card>;
  if (!selected) {
    return (
      <Card>
        <EmptyState
          icon={<FolderPlus />}
          title="Add your first repository"
          description="CodeScope analyses one repository at a time. Add one to see its health, complexity and dependencies."
          action={<LinkButton to="/repositories?add=1" variant="primary">Add repository</LinkButton>}
        />
      </Card>
    );
  }
  return <>{children(selected)}</>;
}

/**
 * Wraps a repository-scoped page that needs completed analysis data. Handles every state the
 * page would otherwise repeat: repositories loading/failing, none selected, never analyzed,
 * analyzing, failed, then data loading / error / success.
 */
export function RepoData<T>({ load, skeleton, children }: RepoDataProps<T>) {
  return (
    <RepoGate skeleton={skeleton}>
      {(repo) => (repo.latestRunId ? <Loaded key={repo.id} repo={repo} load={load} skeleton={skeleton}>{children}</Loaded> : <NotAnalyzed repo={repo} />)}
    </RepoGate>
  );
}

function Loaded<T>({ repo, load, skeleton, children }: { repo: Repository } & RepoDataProps<T>) {
  const { source } = useData();
  const resource = useResource((signal) => load(source, repo, signal), [source, repo.id, repo.latestRunId]);
  if (resource.status === "loading") return <>{skeleton ?? <LoadingBlock rows={5} />}</>;
  if (resource.status === "error") return <Card><ErrorState error={resource.error} onRetry={resource.reload} /></Card>;
  return <>{children(resource.data, repo, resource)}</>;
}

function NotAnalyzed({ repo }: { repo: Repository }) {
  const { start, starting } = useStartAnalysis();
  if (repo.status === "analyzing") {
    return (
      <Card>
        <EmptyState icon={<Play />} title="Analysis in progress" description={`${repo.name} is being analyzed. Results appear here when the run finishes.`} action={<LinkButton to="/analysis" variant="primary">View progress</LinkButton>} />
      </Card>
    );
  }
  const failed = repo.status === "failed";
  return (
    <Card>
      <EmptyState
        icon={failed ? <History /> : <Play />}
        title={failed ? "The last analysis failed" : "No analysis yet"}
        description={failed ? `${repo.name} has no completed analysis. Check the run history for the cause, then run it again.` : `${repo.name} hasn't been analyzed. Run an analysis to populate this page.`}
        action={
          <>
            <Button variant="primary" icon={<Play aria-hidden className="size-3.5" />} loading={starting} onClick={() => void start(repo)}>
              {failed ? "Run again" : "Run first analysis"}
            </Button>
            {failed ? <LinkButton to="/history">View history</LinkButton> : null}
          </>
        }
      />
    </Card>
  );
}
