import { lazy, type ReactNode } from "react";
import { BrowserRouter, Route, Routes } from "react-router";
import { DataProvider } from "@/data/DataProvider";
import { RepositoryProvider } from "@/data/RepositoryContext";
import type { CodeScopeData } from "@/data/types";
import { ThemeProvider } from "@/shared/theme/ThemeProvider";
import { ToastProvider } from "@/shared/ui/Toast";
import { AppShell } from "./AppShell";
import { NotFoundPage } from "./NotFoundPage";

const page = <T extends string>(loader: () => Promise<Record<T, React.ComponentType>>, name: T) =>
  lazy(async () => ({ default: (await loader())[name] }));

const OverviewPage = page(() => import("@/features/overview/OverviewPage"), "OverviewPage");
const RepositoriesPage = page(() => import("@/features/repositories/RepositoriesPage"), "RepositoriesPage");
const AnalysisPage = page(() => import("@/features/analysis/AnalysisPage"), "AnalysisPage");
const HealthPage = page(() => import("@/features/health/HealthPage"), "HealthPage");
const ComplexityPage = page(() => import("@/features/complexity/ComplexityPage"), "ComplexityPage");
const DependenciesPage = page(() => import("@/features/dependencies/DependenciesPage"), "DependenciesPage");
const ArchitecturePage = page(() => import("@/features/architecture/ArchitecturePage"), "ArchitecturePage");
const HistoryPage = page(() => import("@/features/history/HistoryPage"), "HistoryPage");
const RunDetailPage = page(() => import("@/features/history/RunDetailPage"), "RunDetailPage");
const ReportsPage = page(() => import("@/features/reports/ReportsPage"), "ReportsPage");
const SettingsPage = page(() => import("@/features/settings/SettingsPage"), "SettingsPage");

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<OverviewPage />} />
        <Route path="repositories" element={<RepositoriesPage />} />
        <Route path="analysis" element={<AnalysisPage />} />
        <Route path="health" element={<HealthPage />} />
        <Route path="complexity" element={<ComplexityPage />} />
        <Route path="dependencies" element={<DependenciesPage />} />
        <Route path="architecture" element={<ArchitecturePage />} />
        <Route path="history" element={<HistoryPage />} />
        <Route path="history/:runId" element={<RunDetailPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

/** Providers shared by the app and by tests (which pass their own router and data source). */
export function AppProviders({ children, source }: { children: ReactNode; source?: CodeScopeData }) {
  return (
    <ThemeProvider>
      <DataProvider {...(source ? { sourceOverride: source } : {})}>
        <ToastProvider>
          <RepositoryProvider>{children}</RepositoryProvider>
        </ToastProvider>
      </DataProvider>
    </ThemeProvider>
  );
}

export function App() {
  return (
    <AppProviders>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AppProviders>
  );
}
