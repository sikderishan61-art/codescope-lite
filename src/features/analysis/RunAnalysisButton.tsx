import { Play } from "lucide-react";
import { useRepositories } from "@/data/RepositoryContext";
import { Button } from "@/shared/ui/Button";
import { useStartAnalysis } from "./useStartAnalysis";

/** Starts an analysis of the selected repository. */
export function RunAnalysisButton({ variant = "primary", label = "Run analysis" }: { variant?: "primary" | "secondary"; label?: string }) {
  const { selected } = useRepositories();
  const { start, starting } = useStartAnalysis();
  const running = selected?.status === "analyzing";
  return (
    <Button variant={variant} icon={<Play aria-hidden className="size-3.5" />} loading={starting} disabled={!selected || running} onClick={() => selected && void start(selected)}>
      {running ? "Analysis running" : label}
    </Button>
  );
}
