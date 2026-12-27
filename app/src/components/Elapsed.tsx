import { useElapsed } from "@/lib/time";
import { cn } from "@/lib/utils";

/** Live elapsed time since an ISO timestamp, styled in the mono annotation face. */
export function Elapsed({
  since,
  className,
}: {
  since: string;
  className?: string;
}) {
  return (
    <span className={cn("mono-annotation text-ink-muted", className)}>
      {useElapsed(since)}
    </span>
  );
}
