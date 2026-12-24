import { useMemo, useState, type KeyboardEvent, type ReactNode } from "react";
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, ChevronsUpDown } from "lucide-react";
import { cn } from "@/shared/lib/cn";
import { IconButton } from "./Button";

export interface Column<T> {
  id: string;
  header: string;
  cell: (row: T) => ReactNode;
  /** Provide to make the column sortable. */
  sortValue?: (row: T) => string | number | null;
  align?: "left" | "right";
  /** Hide the column below this breakpoint to keep narrow screens readable. */
  hideBelow?: "sm" | "md" | "lg";
  className?: string;
}

export type SortDirection = "asc" | "desc";

const hideClass = { sm: "hidden sm:table-cell", md: "hidden md:table-cell", lg: "hidden lg:table-cell" } as const;

interface DataTableProps<T> {
  columns: readonly Column<T>[];
  rows: readonly T[];
  rowKey: (row: T) => string;
  /** Visually hidden caption that names the table for screen readers. */
  caption: string;
  defaultSort?: { columnId: string; direction: SortDirection };
  pageSize?: number;
  onRowActivate?: (row: T) => void;
  selectedKey?: string | null;
  empty?: ReactNode;
  className?: string;
}

export function DataTable<T>({ columns, rows, rowKey, caption, defaultSort, pageSize = 15, onRowActivate, selectedKey, empty, className }: DataTableProps<T>) {
  const [sort, setSort] = useState(defaultSort ?? null);
  const [page, setPage] = useState(0);

  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.id === sort.columnId);
    const get = col?.sortValue;
    if (!get) return rows;
    const dir = sort.direction === "asc" ? 1 : -1;
    return [...rows].sort((a, b) => {
      const av = get(a);
      const bv = get(b);
      if (av === bv) return 0;
      if (av === null) return 1;
      if (bv === null) return -1;
      return (typeof av === "number" && typeof bv === "number" ? av - bv : String(av).localeCompare(String(bv))) * dir;
    });
  }, [rows, sort, columns]);

  const pageCount = Math.max(1, Math.ceil(sorted.length / pageSize));
  const current = Math.min(page, pageCount - 1);
  const visible = sorted.slice(current * pageSize, current * pageSize + pageSize);

  const toggleSort = (id: string) => {
    setPage(0);
    setSort((prev) => (prev?.columnId === id ? { columnId: id, direction: prev.direction === "asc" ? "desc" : "asc" } : { columnId: id, direction: "desc" }));
  };

  const onKey = (e: KeyboardEvent<HTMLTableRowElement>, row: T) => {
    if (!onRowActivate) return;
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onRowActivate(row);
    }
  };

  if (rows.length === 0 && empty) return <>{empty}</>;

  return (
    <div className={className}>
      <div className="scroll-thin relative overflow-x-auto">
        <table className="w-full border-collapse text-[13px]">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr className="border-b border-line">
              {columns.map((c) => {
                const active = sort?.columnId === c.id;
                const ariaSort = !c.sortValue ? undefined : active ? (sort.direction === "asc" ? "ascending" : "descending") : "none";
                return (
                  <th key={c.id} scope="col" aria-sort={ariaSort} className={cn("px-4 py-2 text-xs font-medium whitespace-nowrap text-muted", c.align === "right" ? "text-right" : "text-left", c.hideBelow && hideClass[c.hideBelow])}>
                    {c.sortValue ? (
                      <button type="button" onClick={() => toggleSort(c.id)} className={cn("-mx-1.5 inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:bg-hover hover:text-fg", c.align === "right" && "flex-row-reverse", active && "text-fg")}>
                        {c.header}
                        {active ? sort.direction === "asc" ? <ArrowUp aria-hidden className="size-3" /> : <ArrowDown aria-hidden className="size-3" /> : <ChevronsUpDown aria-hidden className="size-3 opacity-50" />}
                      </button>
                    ) : (
                      c.header
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => {
              const key = rowKey(row);
              return (
                <tr
                  key={key}
                  tabIndex={onRowActivate ? 0 : undefined}
                  aria-selected={onRowActivate ? key === selectedKey : undefined}
                  onClick={onRowActivate ? () => onRowActivate(row) : undefined}
                  onKeyDown={onRowActivate ? (e) => onKey(e, row) : undefined}
                  className={cn("border-b border-line last:border-b-0", onRowActivate && "cursor-pointer hover:bg-hover focus-visible:bg-hover", key === selectedKey && "bg-accent-soft")}
                >
                  {columns.map((c) => (
                    <td key={c.id} className={cn("px-4 py-2.5 align-middle", c.align === "right" && "text-right tnum", c.hideBelow && hideClass[c.hideBelow], c.className)}>
                      {c.cell(row)}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {sorted.length > pageSize ? (
        <nav aria-label={`${caption} pagination`} className="flex items-center justify-between border-t border-line px-4 py-2 text-xs text-muted">
          <span className="tnum" aria-live="polite">
            {current * pageSize + 1}–{Math.min(sorted.length, (current + 1) * pageSize)} of {sorted.length}
          </span>
          <span className="flex items-center gap-1">
            <IconButton label="Previous page" disabled={current === 0} onClick={() => setPage(current - 1)}>
              <ChevronLeft aria-hidden className="size-4" />
            </IconButton>
            <IconButton label="Next page" disabled={current >= pageCount - 1} onClick={() => setPage(current + 1)}>
              <ChevronRight aria-hidden className="size-4" />
            </IconButton>
          </span>
        </nav>
      ) : null}
    </div>
  );
}
