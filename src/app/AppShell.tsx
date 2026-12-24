import { Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { Menu, Moon, Sun, X } from "lucide-react";
import { useData } from "@/data/DataProvider";
import { useTheme } from "@/shared/theme/ThemeProvider";
import { IconButton } from "@/shared/ui/Button";
import { Badge } from "@/shared/ui/Badge";
import { LoadingBlock } from "@/shared/ui/states";
import { cn } from "@/shared/lib/cn";
import { Breadcrumbs } from "./Breadcrumbs";
import { DataModeBanner } from "./DataModeBanner";
import { NAV_GROUPS, SETTINGS_ITEM, type NavItem } from "./navigation";
import { RepoSelector } from "./RepoSelector";

function Logo() {
  return (
    <Link to="/" className="flex items-center gap-2 rounded-md px-2 py-1 text-[15px] font-semibold tracking-tight text-fg">
      <svg aria-hidden width="22" height="22" viewBox="0 0 32 32">
        <rect width="32" height="32" rx="7" fill="var(--accent)" />
        <circle cx="15" cy="15" r="6.5" fill="none" stroke="var(--accent-fg)" strokeWidth="2.6" />
        <path d="M20 20l5 5" stroke="var(--accent-fg)" strokeWidth="2.6" strokeLinecap="round" />
      </svg>
      CodeScope
    </Link>
  );
}

function NavEntry({ item }: { item: NavItem }) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.path}
      end={item.path === "/"}
      className={({ isActive }) =>
        cn("group flex h-8 items-center gap-2.5 rounded-md px-2.5 text-[13px] font-medium transition-colors", isActive ? "bg-hover text-fg" : "text-muted hover:bg-hover/60 hover:text-fg")
      }
    >
      {({ isActive }) => (
        <>
          <Icon aria-hidden className={cn("size-4 shrink-0", isActive ? "text-accent-strong" : "text-subtle group-hover:text-muted")} />
          {item.label}
        </>
      )}
    </NavLink>
  );
}

function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col" onClick={(e) => (e.target as HTMLElement).closest("a") && onNavigate?.()}>
      <div className="flex h-14 shrink-0 items-center px-3">
        <Logo />
      </div>
      <nav aria-label="Primary" className="scroll-thin min-h-0 flex-1 space-y-5 overflow-y-auto px-3 pt-2 pb-4">
        {NAV_GROUPS.map((g) => (
          <div key={g.label}>
            <p className="mb-1 px-2.5 text-xs font-medium text-subtle">{g.label}</p>
            <ul className="space-y-0.5">
              {g.items.map((item) => (
                <li key={item.path}>
                  <NavEntry item={item} />
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      <div className="shrink-0 border-t border-line p-3">
        <NavEntry item={SETTINGS_ITEM} />
      </div>
    </div>
  );
}

export function AppShell() {
  const { mode } = useData();
  const { resolved, toggle } = useTheme();
  const [navOpen, setNavOpen] = useState(false);
  const { pathname } = useLocation();
  const mainRef = useRef<HTMLElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const drawerRef = useRef<HTMLElement>(null);

  useEffect(() => {
    setNavOpen(false);
    mainRef.current?.scrollTo?.({ top: 0 });
    window.scrollTo?.({ top: 0 });
  }, [pathname]);

  useEffect(() => {
    if (!navOpen) return;
    drawerRef.current?.querySelector<HTMLElement>("button, a")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setNavOpen(false);
        menuButtonRef.current?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [navOpen]);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[232px_minmax(0,1fr)]">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[70] focus:rounded-md focus:bg-accent focus:px-3 focus:py-2 focus:text-accent-fg">
        Skip to content
      </a>

      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-dvh border-r border-line bg-surface lg:block">
        <SidebarContent />
      </aside>

      {/* Mobile / tablet drawer */}
      {navOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div aria-hidden className="absolute inset-0 bg-(--overlay) [animation:cs-fade-in_120ms_ease-out]" onClick={() => setNavOpen(false)} />
          <aside ref={drawerRef} aria-label="Navigation" className="absolute inset-y-0 left-0 w-[17rem] max-w-[85vw] border-r border-line bg-surface [animation:cs-slide-in-left_160ms_ease-out]">
            <div className="absolute top-3 right-2">
              <IconButton label="Close navigation" onClick={() => setNavOpen(false)}>
                <X aria-hidden className="size-4" />
              </IconButton>
            </div>
            <SidebarContent onNavigate={() => setNavOpen(false)} />
          </aside>
        </div>
      ) : null}

      <div className="flex min-h-dvh min-w-0 flex-col" inert={navOpen || undefined}>
        <DataModeBanner />
        <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-2 border-b border-line bg-canvas/85 px-3 backdrop-blur sm:px-6 lg:px-8">
          <button
            ref={menuButtonRef}
            type="button"
            aria-label="Open navigation"
            aria-expanded={navOpen}
            onClick={() => setNavOpen(true)}
            className="grid size-8 place-items-center rounded-md text-muted hover:bg-hover hover:text-fg lg:hidden"
          >
            <Menu aria-hidden className="size-5" />
          </button>
          <div className="lg:hidden">
            <Logo />
          </div>
          <div className="ml-1 hidden min-w-0 sm:block lg:ml-0">
            <RepoSelector />
          </div>
          <div className="ml-auto flex items-center gap-2">
            {mode === "fixtures" ? <Badge tone="warn" className="hidden sm:inline-flex">Sample data</Badge> : null}
            <IconButton label={resolved === "dark" ? "Switch to light theme" : "Switch to dark theme"} onClick={toggle}>
              {resolved === "dark" ? <Sun aria-hidden className="size-4" /> : <Moon aria-hidden className="size-4" />}
            </IconButton>
          </div>
        </header>
        <div className="border-b border-line px-3 py-2 sm:hidden">
          <RepoSelector />
        </div>
        <main id="main" ref={mainRef} tabIndex={-1} className="mx-auto w-full max-w-[1280px] flex-1 px-4 py-6 outline-none sm:px-6 lg:px-8">
          <Breadcrumbs />
          <Suspense fallback={<LoadingBlock label="Loading page" rows={4} />}>
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  );
}
