import { useEffect, useState } from "react";

import { Disconnected } from "@/app/Disconnected";
import { FirstStep } from "@/app/FirstStep";
import { WorkspaceShell, type Display } from "@/app/WorkspaceShell";
import { useWorkspaces, useWorkspaceWait } from "@/app/workspaces";
import { onDisplay } from "@/lib/host";
import { useOnline } from "@/lib/online";

/**
 * The workspace the app shows, or picking one first when it shows none. Everything of a workspace mounts afresh for
 * each, so nothing of the last one shows in the next.
 */
export function App() {
  const [display, setDisplay] = useState<Display>({
    fullscreen: false,
    expandable: false,
  });
  const { shown } = useWorkspaces();
  useWorkspaceWait(shown === null);
  const online = useOnline();
  const [dismissed, setDismissed] = useState(false);
  // The next time the server stops is shown again.
  if (online && dismissed) {
    setDismissed(false);
  }

  useEffect(
    () =>
      onDisplay(({ mode, available }) =>
        setDisplay({
          fullscreen: mode === "fullscreen",
          expandable: mode !== "fullscreen" && available.includes("fullscreen"),
        }),
      ),
    [],
  );

  return (
    <>
      {shown === null ? (
        <FirstStep fullscreen={display.fullscreen} />
      ) : (
        <WorkspaceShell key={shown} display={display} />
      )}
      <Disconnected
        open={!online && !dismissed}
        onClose={() => setDismissed(true)}
      />
    </>
  );
}
