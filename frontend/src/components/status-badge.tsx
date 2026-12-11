import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";

const VARIANT = {
  done: "secondary", queued: "outline", running: "outline", failed: "destructive",
  confirmed: "destructive", dismissed: "secondary",
} as const;

export function StatusBadge({ status }: { status: keyof typeof VARIANT | string }) {
  const variant = VARIANT[status as keyof typeof VARIANT] ?? "outline";
  return (
    <Badge variant={variant}>
      {(status === "queued" || status === "running") && <Spinner data-icon="inline-start" />}
      {status}
    </Badge>
  );
}
