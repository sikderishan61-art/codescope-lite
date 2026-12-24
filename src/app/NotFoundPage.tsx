import { Compass } from "lucide-react";
import { LinkButton } from "@/shared/ui/Button";
import { Card } from "@/shared/ui/Card";
import { EmptyState } from "@/shared/ui/states";

export function NotFoundPage() {
  return (
    <>
    <h1 className="sr-only">Page not found</h1>
    <Card>
      <EmptyState icon={<Compass />} title="Page not found" description="This address doesn't match a CodeScope page. Use the navigation to find what you need." action={<LinkButton to="/" variant="primary">Go to Overview</LinkButton>} />
    </Card>
    </>
  );
}
