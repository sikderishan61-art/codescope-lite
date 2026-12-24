import { FileText, FolderGit2, Gauge, HeartPulse, History, Layers, LayoutDashboard, Network, ScanSearch, Settings, type LucideIcon } from "lucide-react";

export interface NavItem {
  path: string;
  label: string;
  icon: LucideIcon;
  /** Pages that show data for the selected repository get the repository in their breadcrumb. */
  repoScoped: boolean;
  /** Short description reused as the page subtitle's fallback and in tests. */
  summary: string;
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: "Workspace",
    items: [
      { path: "/", label: "Overview", icon: LayoutDashboard, repoScoped: true, summary: "Health, trends and hotspots at a glance" },
      { path: "/repositories", label: "Repositories", icon: FolderGit2, repoScoped: false, summary: "Add, select and remove repositories" },
    ],
  },
  {
    label: "Analysis",
    items: [
      { path: "/analysis", label: "Analysis", icon: ScanSearch, repoScoped: true, summary: "Run and monitor analysis" },
      { path: "/health", label: "Code health", icon: HeartPulse, repoScoped: true, summary: "Score, categories and issues" },
      { path: "/complexity", label: "Complexity", icon: Gauge, repoScoped: true, summary: "Explore complexity by file and function" },
      { path: "/dependencies", label: "Dependencies", icon: Network, repoScoped: true, summary: "Module graph, cycles and packages" },
      { path: "/architecture", label: "Architecture", icon: Layers, repoScoped: true, summary: "Layers, rules and violations" },
    ],
  },
  {
    label: "Records",
    items: [
      { path: "/history", label: "History", icon: History, repoScoped: true, summary: "Every analysis run" },
      { path: "/reports", label: "Reports", icon: FileText, repoScoped: true, summary: "Generate and download reports" },
    ],
  },
];

export const SETTINGS_ITEM: NavItem = { path: "/settings", label: "Settings", icon: Settings, repoScoped: false, summary: "Appearance, analysis defaults and system status" };

export const ALL_NAV_ITEMS: NavItem[] = [...NAV_GROUPS.flatMap((g) => g.items), SETTINGS_ITEM];

export function findNavItem(pathname: string): NavItem | undefined {
  if (pathname === "/") return ALL_NAV_ITEMS[0];
  return ALL_NAV_ITEMS.find((i) => i.path !== "/" && (pathname === i.path || pathname.startsWith(`${i.path}/`)));
}
