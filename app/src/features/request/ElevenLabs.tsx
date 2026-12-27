import type { ComponentProps } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { signIn, useElevenLabs } from "@/features/settings/lib/providers";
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

/** What stands in the way of a request to ElevenLabs while the person is not signed in to it, and the way in. */
export function ElevenLabsSignIn({
  wanted,
}: {
  /** Whether requests go to ElevenLabs, so whether the person is signed in matters. */
  wanted: boolean;
}) {
  const { signedIn, signingIn, error } = useElevenLabs(wanted);
  if (!wanted || signedIn !== false) {
    return null;
  }
  return (
    <Notice
      tone="neutral"
      icon="warning"
      title="You are not signed in to ElevenLabs."
    >
      {error && <p className="mb-1.5">{error}</p>}
      <Button
        size="sm"
        variant="secondary"
        disabled={signingIn}
        onClick={() => void signIn()}
      >
        {signingIn ? "Signing in" : "Sign in"}
      </Button>
    </Notice>
  );
}
