import { ChevronsUpDown, FolderGit2, Plus } from "lucide-react";
import { Link } from "react-router";
import { useRepositories } from "@/data/RepositoryContext";
import { Badge } from "@/shared/ui/Badge";
import { Skeleton } from "@/shared/ui/states";
import { SelectMenu, type MenuOption } from "@/shared/ui/SelectMenu";
import { formatCompact } from "@/shared/lib/format";
import type { Repository } from "@/domain/types";

const statusBadge = (r: Repository) =>
  r.status === "analyzing" ? <Badge tone="accent">Analyzing</Badge> : r.status === "failed" ? <Badge tone="critical">Failed</Badge> : r.status === "never_analyzed" ? <Badge>New</Badge> : null;

/** Header control that switches the repository every analysis page is scoped to. */
export function RepoSelector() {
  const { list, repositories, selected, select } = useRepositories();

  if (list.status === "loading") return <Skeleton className="h-8 w-48" />;
  if (list.status === "error") {
    return (
      <span className="inline-flex h-8 items-center gap-2 rounded-md border border-line px-2.5 text-[13px] text-muted">
        <FolderGit2 aria-hidden className="size-4" /> Repositories unavailable
      </span>
    );
  }

  const options: MenuOption[] = repositories.map((r) => ({
    value: r.id,
    label: r.name,
    description: r.loc ? `${r.primaryLanguage ?? "—"} · ${formatCompact(r.loc)} lines` : "Not analyzed yet",
    meta: statusBadge(r),
  }));

  return (
    <SelectMenu
      label="Repositories"
      value={selected?.id ?? null}
      options={options}
      onChange={select}
      searchPlaceholder="Find a repository"
      footer={
        <Link to="/repositories" className="flex items-center gap-2 rounded-md px-2.5 py-1.5 text-[13px] text-muted hover:bg-hover hover:text-fg">
          <Plus aria-hidden className="size-3.5" /> {repositories.length ? "Manage repositories" : "Add a repository"}
        </Link>
      }
      trigger={({ props }) => (
        <button
          type="button"
          {...props}
          aria-label={selected ? `Repository: ${selected.name}. Change repository` : "Select repository"}
          className="inline-flex h-8 max-w-[min(18rem,60vw)] items-center gap-2 rounded-md border border-line bg-raised px-2.5 text-[13px] hover:border-line-strong"
        >
          <FolderGit2 aria-hidden className="size-4 shrink-0 text-muted" />
          <span className="truncate font-medium text-fg">{selected ? selected.name : "No repository"}</span>
          <ChevronsUpDown aria-hidden className="size-3.5 shrink-0 text-subtle" />
        </button>
      )}
    />
  );
}
