import type { ImageRunStatus } from "@/api/types";
import { Elapsed } from "@/components/Elapsed";
import { Icon } from "@/components/ui/icon";
import { LoadingMark } from "@/components/ui/loading-mark";
import { failed, statusLabel } from "@/lib/format";
import { cn } from "@/lib/utils";

/**
 * How an image's last run went. Only failures have a hue; done is ink and a check. While it works, `since` adds the
 * time it has been at it.
 */
export function StatusMark({
  status,
  since,
  className,
}: {
  status: ImageRunStatus;
  since?: string;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex min-w-0 shrink-0 items-center gap-1.5 text-label whitespace-nowrap",
        failed(status) && "text-danger",
        status === "cancelled" && "text-ink-muted",
        className,
      )}
    >
      {status === "running" && <LoadingMark />}
      {status === "done" && <Icon name="check" />}
      {failed(status) && <Icon name="warning" />}
      {status === "cancelled" && <Icon name="stop" />}
      {statusLabel(status)}
      {status === "running" && since && <Elapsed since={since} />}
    </span>
  );
}
