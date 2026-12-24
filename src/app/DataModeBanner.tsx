import { FlaskConical } from "lucide-react";
import { Link } from "react-router";
import { useData } from "@/data/DataProvider";

/** Always visible while dev fixtures are active, so sample data can't be mistaken for analysis. */
export function DataModeBanner() {
  const { mode } = useData();
  if (mode !== "fixtures") return null;
  return (
    <div role="note" className="flex items-start gap-2 border-b border-warn/40 bg-warn-soft px-4 py-2 text-[13px] text-fg sm:items-center sm:justify-center">
      <FlaskConical aria-hidden className="mt-0.5 size-4 shrink-0 text-warn-text sm:mt-0" />
      <p>
        <strong className="font-semibold">Sample data.</strong> These screens show development fixtures for fictional repositories, not a real analysis.{" "}
        <Link to="/settings" className="underline underline-offset-2 hover:no-underline">
          Switch data source
        </Link>
      </p>
    </div>
  );
}
