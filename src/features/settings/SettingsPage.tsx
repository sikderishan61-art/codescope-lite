import { useEffect, useState } from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import type { AnalysisSchedule, WorkspaceSettings } from "@/domain/types";
import { useData } from "@/data/DataProvider";
import { DEFAULT_FIXTURE_OPTIONS, readFixtureOptions, writeFixtureOptions, type FixtureFailure } from "@/data/fixtures/options";
import { SystemStatusPanel } from "@/features/system-status/SystemStatusPanel";
import { useSystemStatus } from "@/features/system-status/useSystemStatus";
import { env } from "@/shared/config/env";
import { useResource } from "@/shared/hooks/useResource";
import { describeError } from "@/shared/lib/errors";
import { useTheme, type ThemePreference } from "@/shared/theme/ThemeProvider";
import { Button } from "@/shared/ui/Button";
import { Card, CardBody, CardHeader } from "@/shared/ui/Card";
import { Field, NumberInput, Segmented, Select, Switch, Textarea } from "@/shared/ui/fields";
import { PageHeader } from "@/shared/ui/PageHeader";
import { ErrorState, Skeleton } from "@/shared/ui/states";
import { useToast } from "@/shared/ui/Toast";

export function SettingsPage() {
  return (
    <>
      <PageHeader title="Settings" description="Appearance, analysis defaults and system status." />
      <div className="max-w-3xl space-y-4">
        <AppearanceCard />
        <DataSourceCard />
        <AnalysisSettingsCard />
        <SystemCard />
        <Card>
          <CardHeader title="About" />
          <CardBody>
            <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-[13px]">
              <dt className="text-muted">API base URL</dt><dd><code>{env.apiBaseUrl}</code></dd>
              <dt className="text-muted">Frontend</dt><dd className="text-fg">CodeScope web 0.2.0 (Phase 2)</dd>
            </dl>
          </CardBody>
        </Card>
      </div>
    </>
  );
}

function AppearanceCard() {
  const { preference, setPreference } = useTheme();
  return (
    <Card aria-labelledby="appearance">
      <CardHeader id="appearance" title="Appearance" description="Dark is the default. System follows your operating system." />
      <CardBody>
        <Segmented<ThemePreference>
          label="Theme"
          value={preference}
          onChange={setPreference}
          options={[
            { value: "dark", label: "Dark", icon: <Moon aria-hidden className="size-3.5" /> },
            { value: "light", label: "Light", icon: <Sun aria-hidden className="size-3.5" /> },
            { value: "system", label: "System", icon: <Monitor aria-hidden className="size-3.5" /> },
          ]}
        />
      </CardBody>
    </Card>
  );
}

function DataSourceCard() {
  const { mode, setMode, fixturesAllowed } = useData();
  const [opts, setOpts] = useState(readFixtureOptions);
  const update = (next: typeof opts) => {
    setOpts(next);
    writeFixtureOptions(next);
  };
  return (
    <Card aria-labelledby="datasource">
      <CardHeader id="datasource" title="Data source" description="Where CodeScope reads repositories and analysis results from." />
      <CardBody className="space-y-4">
        {fixturesAllowed ? (
          <>
            <Segmented
              label="Data source"
              value={mode}
              onChange={setMode}
              options={[
                { value: "api", label: "Backend API" },
                { value: "fixtures", label: "Sample data (dev fixtures)" },
              ]}
            />
            <p className="text-[13px] text-muted">
              {mode === "api" ? (
                <>Requests go to <code>{env.apiBaseUrl}</code>. Screens show loading, empty or error states until the backend provides the data.</>
              ) : (
                <>Sample data is generated in your browser for fictional repositories. It is <strong className="text-fg">not</strong> the result of a real analysis, and a banner stays visible while it is on.</>
              )}
            </p>
            {mode === "fixtures" ? (
              <div className="grid gap-4 border-t border-line pt-4 sm:grid-cols-2">
                <Field label="Simulated latency" hint="Makes loading states visible.">
                  {(a) => (
                    <Select {...{ id: a.id }} value={String(opts.latencyMs)} onChange={(e) => update({ ...opts, latencyMs: Number(e.target.value) })}>
                      <option value="0">None</option><option value="450">Short (450 ms)</option><option value="1500">Long (1.5 s)</option>
                    </Select>
                  )}
                </Field>
                <Field label="Simulated failure" hint="Applies to the next request; reload a page to see it.">
                  {(a) => (
                    <Select {...{ id: a.id }} value={opts.failure} onChange={(e) => update({ ...opts, failure: e.target.value as FixtureFailure })}>
                      <option value="none">None</option><option value="error">Every request fails</option><option value="empty">Lists come back empty</option>
                    </Select>
                  )}
                </Field>
                <div className="sm:col-span-2"><Button size="sm" onClick={() => update(DEFAULT_FIXTURE_OPTIONS)}>Reset simulation</Button></div>
              </div>
            ) : null}
          </>
        ) : (
          <p className="text-[13px] text-muted">This build reads from the backend API at <code>{env.apiBaseUrl}</code>.</p>
        )}
      </CardBody>
    </Card>
  );
}

function AnalysisSettingsCard() {
  const { source } = useData();
  const { notify } = useToast();
  const loaded = useResource((signal) => source.getSettings({ signal }), [source]);
  const [draft, setDraft] = useState<WorkspaceSettings | null>(null);
  const [excludes, setExcludes] = useState("");
  const [saving, setSaving] = useState(false);

  // Reset the form only when the server copy changes (initial load, or after a save), never on re-render.
  const serverCopy = loaded.status === "success" ? loaded.data : null;
  useEffect(() => {
    if (serverCopy) {
      setDraft(serverCopy);
      setExcludes(serverCopy.analysis.excludePatterns.join("\n"));
    }
  }, [serverCopy]);

  const patterns = excludes.split("\n").map((s) => s.trim()).filter(Boolean);
  const base = loaded.status === "success" ? loaded.data : null;
  const dirty = !!draft && !!base && JSON.stringify({ ...draft, analysis: { ...draft.analysis, excludePatterns: patterns } }) !== JSON.stringify(base);
  const thresholdError = draft && (!Number.isInteger(draft.analysis.complexityThreshold) || draft.analysis.complexityThreshold < 1 || draft.analysis.complexityThreshold > 100) ? "Enter a whole number from 1 to 100." : null;

  const save = async () => {
    if (!draft || thresholdError) return;
    setSaving(true);
    try {
      await source.saveSettings({ ...draft, analysis: { ...draft.analysis, excludePatterns: patterns } });
      notify("Settings saved.");
      loaded.reload();
    } catch (e) {
      notify(`${describeError(e).title}. ${describeError(e).message}`, "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card aria-labelledby="analysis-settings">
      <CardHeader id="analysis-settings" title="Analysis defaults" description="Applied to every repository in this workspace." />
      {loaded.status === "loading" ? (
        <CardBody className="space-y-3"><Skeleton className="h-8 w-full" /><Skeleton className="h-20 w-full" /><Skeleton className="h-8 w-2/3" /></CardBody>
      ) : loaded.status === "error" ? (
        <ErrorState error={loaded.error} onRetry={loaded.reload} />
      ) : draft ? (
        <form onSubmit={(e) => { e.preventDefault(); void save(); }} noValidate>
          <CardBody className="space-y-5">
            <Field label="Complexity threshold" hint="Functions above this cyclomatic complexity are flagged." error={thresholdError}>
              {(a) => <NumberInput {...a} className="max-w-32" min={1} max={100} value={draft.analysis.complexityThreshold} onChange={(e) => setDraft({ ...draft, analysis: { ...draft.analysis, complexityThreshold: Number(e.target.value) } })} />}
            </Field>
            <Field label="Excluded paths" hint="One glob pattern per line.">
              {(a) => <Textarea {...a} rows={4} value={excludes} onChange={(e) => setExcludes(e.target.value)} spellCheck={false} />}
            </Field>
            <Field label="Scheduled analysis">
              {(a) => (
                <Select {...{ id: a.id }} className="max-w-48" value={draft.analysis.schedule} onChange={(e) => setDraft({ ...draft, analysis: { ...draft.analysis, schedule: e.target.value as AnalysisSchedule } })}>
                  <option value="off">Off (manual only)</option><option value="daily">Daily</option><option value="weekly">Weekly</option>
                </Select>
              )}
            </Field>
            <Switch label="Analyze on push" description="Start an analysis when new commits reach the default branch." checked={draft.analysis.analyzeOnPush} onChange={(v) => setDraft({ ...draft, analysis: { ...draft.analysis, analyzeOnPush: v } })} />
            <div className="space-y-4 border-t border-line pt-5">
              <Switch label="Regression alerts" description="Notify when a run lowers the health score." checked={draft.notifications.regressionAlerts} onChange={(v) => setDraft({ ...draft, notifications: { ...draft.notifications, regressionAlerts: v } })} />
              <Switch label="Weekly digest" description="A summary of changes every Monday." checked={draft.notifications.weeklyDigest} onChange={(v) => setDraft({ ...draft, notifications: { ...draft.notifications, weeklyDigest: v } })} />
            </div>
          </CardBody>
          <footer className="flex items-center justify-end gap-2 border-t border-line px-4 py-3">
            {dirty ? <span className="mr-auto text-xs text-muted">Unsaved changes</span> : null}
            <Button disabled={!dirty || saving} onClick={() => { if (base) { setDraft(base); setExcludes(base.analysis.excludePatterns.join("\n")); } }}>Discard</Button>
            <Button variant="primary" type="submit" loading={saving} disabled={!dirty || !!thresholdError}>Save changes</Button>
          </footer>
        </form>
      ) : null}
    </Card>
  );
}

function SystemCard() {
  const { status, refresh } = useSystemStatus();
  return <SystemStatusPanel status={status} onRefresh={refresh} />;
}
