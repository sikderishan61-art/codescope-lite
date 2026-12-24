import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from "react";
import { Check } from "lucide-react";
import { cn } from "@/shared/lib/cn";

export interface MenuOption {
  value: string;
  label: string;
  description?: ReactNode;
  /** Right-aligned content, e.g. a status badge. */
  meta?: ReactNode;
}

interface Props {
  value: string | null;
  options: readonly MenuOption[];
  onChange: (value: string) => void;
  /** Accessible name for the list (e.g. "Repositories"). */
  label: string;
  trigger: (state: { open: boolean; props: Record<string, unknown> }) => ReactNode;
  searchPlaceholder?: string;
  footer?: ReactNode;
  align?: "left" | "right";
}

/** Searchable single-select popover (combobox + listbox pattern) with full keyboard support. */
export function SelectMenu({ value, options, onChange, label, trigger, searchPlaceholder = "Search", footer, align = "left" }: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const triggerWrap = useRef<HTMLDivElement>(null);
  const listId = useId();

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? options.filter((o) => o.label.toLowerCase().includes(q)) : options;
  }, [options, query]);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActive(Math.max(0, options.findIndex((o) => o.value === value)));
    inputRef.current?.focus();
    const onDown = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const close = (restoreFocus: boolean) => {
    setOpen(false);
    if (restoreFocus) triggerWrap.current?.querySelector<HTMLElement>("button")?.focus();
  };
  const choose = (o: MenuOption | undefined) => {
    if (!o) return;
    onChange(o.value);
    close(true);
  };

  return (
    <div ref={rootRef} className="relative">
      <div ref={triggerWrap}>
        {trigger({
          open,
          props: { "aria-haspopup": "listbox", "aria-expanded": open, "aria-label": undefined, onClick: () => setOpen((o) => !o) },
        })}
      </div>
      {open ? (
        <div className={cn("absolute top-full z-40 mt-1.5 w-[min(20rem,calc(100vw-2rem))] rounded-lg border border-line bg-raised [animation:cs-pop-in_120ms_ease-out]", align === "right" ? "right-0" : "left-0")} style={{ boxShadow: "var(--shadow-pop)" }}>
          <div className="border-b border-line p-2">
            <input
              ref={inputRef}
              role="combobox"
              aria-expanded
              aria-controls={listId}
              aria-activedescendant={filtered[active] ? `${listId}-${active}` : undefined}
              aria-label={`Search ${label.toLowerCase()}`}
              value={query}
              placeholder={searchPlaceholder}
              onChange={(e) => {
                setQuery(e.target.value);
                setActive(0);
              }}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown") (e.preventDefault(), setActive((a) => Math.min(filtered.length - 1, a + 1)));
                else if (e.key === "ArrowUp") (e.preventDefault(), setActive((a) => Math.max(0, a - 1)));
                else if (e.key === "Enter") (e.preventDefault(), choose(filtered[active]));
                else if (e.key === "Escape") (e.preventDefault(), close(true));
                else if (e.key === "Tab") setOpen(false);
              }}
              className="h-8 w-full rounded-md border border-line bg-surface px-2.5 text-[13px] text-fg placeholder:text-subtle focus-visible:border-accent focus-visible:outline-0"
            />
          </div>
          <ul id={listId} role="listbox" aria-label={label} className="scroll-thin max-h-64 overflow-y-auto p-1">
            {filtered.length === 0 ? <li className="px-3 py-6 text-center text-[13px] text-muted">No matches</li> : null}
            {filtered.map((o, i) => (
              <li
                key={o.value}
                id={`${listId}-${i}`}
                role="option"
                aria-selected={o.value === value}
                onMouseEnter={() => setActive(i)}
                onClick={() => choose(o)}
                className={cn("flex cursor-pointer items-center gap-2 rounded-md px-2.5 py-1.5 text-[13px]", i === active && "bg-hover")}
              >
                <Check aria-hidden className={cn("size-3.5 shrink-0", o.value === value ? "text-accent-strong" : "opacity-0")} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-fg">{o.label}</span>
                  {o.description ? <span className="block truncate text-xs text-muted">{o.description}</span> : null}
                </span>
                {o.meta}
              </li>
            ))}
          </ul>
          {footer ? <div className="border-t border-line p-1">{footer}</div> : null}
        </div>
      ) : null}
    </div>
  );
}
