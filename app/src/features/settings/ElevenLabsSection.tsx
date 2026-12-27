import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { useListing } from "@/features/images/lib/images";
import { ElevenLabsLink } from "@/features/request/ElevenLabs";
import { signIn, useElevenLabs } from "@/features/settings/lib/providers";
import { SettingsSection } from "@/features/settings/SettingsSection";
import { countLabel } from "@/lib/format";
import { timeOfDay } from "@/lib/time";

const day = new Intl.DateTimeFormat(undefined, {
  month: "short",
  day: "numeric",
});

/**
 * Whether the person is signed in to ElevenLabs, through any agent, and the way in, then the account's credits, as they
 * were before the last image, and the workspace's flow.
 */
export function ElevenLabsSection() {
  const { signedIn, signingIn, error } = useElevenLabs(true);
  const listing = useListing();
  const credits = listing?.credits;
  const flow = listing?.flow;
  return (
    <SettingsSection label="ElevenLabs">
      <div className="flex min-h-6 items-center gap-2">
        <span className="min-w-0 flex-1 text-caption text-ink-muted">
          {signedIn === null
            ? "Checking..."
            : signedIn
              ? "Signed in"
              : "Not signed in"}
        </span>
        {signedIn === false && (
          <Button
            size="sm"
            variant="secondary"
            disabled={signingIn}
            onClick={() => void signIn()}
          >
            {signingIn ? "Signing in" : "Sign in"}
          </Button>
        )}
      </div>
      {error && <Notice className="mt-1">{error}</Notice>}
      {credits ? (
        <div className="mt-1">
          <p>
            <span className="mono-value">
              {countLabel(credits.used)} of {countLabel(credits.limit)}
            </span>{" "}
            credits used
          </p>
          <p className="mt-0.5 text-caption text-ink-muted">
            {credits.resets &&
              `They start over on ${day.format(Date.parse(credits.resets))}. `}
            As they were at {timeOfDay(credits.read)}, before the last image.
            ElevenLabs counts a few minutes behind.
          </p>
        </div>
      ) : (
        listing && (
          <p className="mt-1 text-caption text-ink-muted">
            Credits show after the next ElevenLabs image.
          </p>
        )
      )}
      {flow && (
        <div className="mt-1.5 flex items-center justify-between gap-2">
          <span title={flow.name} className="min-w-0 truncate">
            {flow.name}
          </span>
          <ElevenLabsLink
            url={flow.url}
            variant="secondary"
            size="sm"
            className="shrink-0"
          />
        </div>
      )}
    </SettingsSection>
  );
}
