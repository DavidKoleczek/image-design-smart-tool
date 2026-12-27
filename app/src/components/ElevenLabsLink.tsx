import type { ComponentProps } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { app } from "@/lib/host";
import { cn } from "@/lib/utils";

/** A button that leaves the app for `url` in ElevenLabs, so it takes the pointer and the color of a link. */
export function ElevenLabsLink({
  url,
  className,
  ...props
}: { url: string; className?: string } & Omit<
  ComponentProps<typeof Button>,
  "onClick" | "children" | "className"
>) {
  return (
    <Button
      onClick={() => void app.openLink({ url })}
      className={cn("cursor-pointer hover:text-accent-ink", className)}
      {...props}
    >
      Open in ElevenLabs
      <Icon name="link-out" />
    </Button>
  );
}
