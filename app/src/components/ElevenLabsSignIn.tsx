import { Button } from "@/components/ui/button";
import { Notice } from "@/components/ui/notice";
import { signIn, useElevenLabs } from "@/lib/providers";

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
