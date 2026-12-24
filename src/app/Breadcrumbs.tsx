import { ChevronRight } from "lucide-react";
import { Link, useLocation, useParams } from "react-router";
import { useRepositories } from "@/data/RepositoryContext";
import { findNavItem } from "./navigation";

/** Workspace / repository / page [/ detail]. The last crumb is the current page. */
export function Breadcrumbs() {
  const { pathname } = useLocation();
  const { runId } = useParams();
  const { selected } = useRepositories();
  const item = findNavItem(pathname);

  const crumbs: Array<{ label: string; to?: string | undefined; mono?: boolean }> = [{ label: "Workspace", to: "/" }];
  if (item?.repoScoped && selected) crumbs.push({ label: selected.name, to: "/repositories" });
  if (!item) crumbs.push({ label: "Not found" });
  else if (item.path === "/") crumbs.push({ label: "Overview" });
  else crumbs.push({ label: item.label, to: runId ? item.path : undefined });
  if (runId) crumbs.push({ label: runId.replace(/^run_/, ""), mono: true });

  return (
    <nav aria-label="Breadcrumb" className="mb-4">
      <ol className="flex flex-wrap items-center gap-1 text-[13px] text-muted">
        {crumbs.map((c, i) => {
          const last = i === crumbs.length - 1;
          return (
            <li key={`${c.label}-${i}`} className="flex min-w-0 items-center gap-1">
              {i > 0 ? <ChevronRight aria-hidden className="size-3.5 shrink-0 text-subtle" /> : null}
              {c.to && !last ? (
                <Link to={c.to} className="truncate rounded hover:text-fg hover:underline">
                  {c.label}
                </Link>
              ) : (
                <span aria-current={last ? "page" : undefined} className={last ? "truncate text-fg " + (c.mono ? "font-mono text-xs" : "") : "truncate"}>
                  {c.label}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
