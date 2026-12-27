import { useEffect } from "react";

import { onWorkspaceLost, showWorkspace } from "@/api/client";
import type { AppWorkspaces } from "@/api/types";
import {
  chooseAppWorkspace,
  forgetAppWorkspace,
  openAppWorkspace,
  readAppWorkspaces,
} from "@/api/workspace";
import { describe } from "@/lib/errors";
import { poll } from "@/lib/poll";
import {
  createStore,
  flushWorkspaceStores,
  resetWorkspaceStores,
} from "@/lib/store";

type State = {
  /** Null until read. */
  workspaces: AppWorkspaces | null;
  /** The workspace the view shows: the app's, null before one is picked or once its folder is gone. */
  shown: string | null;
  error: string | null;
  /** Whether a switch the person asked for is on its way. */
  switching: boolean;
};

const store = createStore<State>({
  workspaces: null,
  shown: null,
  error: null,
  switching: false,
});

// Switches go one at a time, so the workspace shown is the one the server answered the last with.
let switching: Promise<unknown> = Promise.resolve();
let pending = 0;

function set(next: Partial<Omit<State, "shown">>) {
  const current = store.get();
  const workspaces = next.workspaces ?? current.workspaces;
  const shown = workspaces?.current ?? null;
  if (shown !== current.shown) {
    // Before the workspace renders, so nothing of the last one shows in it.
    resetWorkspaceStores();
    showWorkspace(shown);
  }
  store.set({ ...current, ...next, shown });
}

/** Read the workspace the app shows, and those opened in it, again. */
export async function refreshWorkspaces(): Promise<void> {
  try {
    set({ workspaces: await readAppWorkspaces() });
  } catch (cause) {
    set({ error: `Could not read the workspaces: ${describe(cause)}` });
  }
}

// A call found the app on another workspace, as after a switch from another view or a session, or on one gone.
onWorkspaceLost(() => void refreshWorkspaces());

/** Switch the app as `ask` does, after any switch already on its way; resolves with whether it did. */
function switchTo(ask: () => Promise<AppWorkspaces>): Promise<boolean> {
  pending += 1;
  set({ switching: true, error: null });
  const asking = switching
    .then(flushWorkspaceStores)
    .then(ask)
    .then(
      (workspaces) => {
        pending -= 1;
        set({ workspaces, switching: pending > 0 });
        return true;
      },
      (cause: unknown) => {
        pending -= 1;
        set({ error: describe(cause), switching: pending > 0 });
        return false;
      },
    );
  switching = asking;
  return asking;
}

/** Switch the app to the workspace at `path`; resolves with whether it did. */
export function openWorkspace(path: string): Promise<boolean> {
  return switchTo(() => openAppWorkspace(path));
}

/**
 * Ask the person for a workspace in their folder dialog, and switch to it; resolves with whether it did. With `isNew`
 * the dialog is for a new one, whose folder they pick or make there.
 */
export async function chooseWorkspace(isNew = false): Promise<boolean> {
  set({ error: null });
  try {
    const path = await chooseAppWorkspace(isNew);
    return path !== null && (await openWorkspace(path));
  } catch (cause) {
    set({ error: describe(cause) });
    return false;
  }
}

/** Drop the workspace at `path` from those offered, leaving its folder as it is. */
export async function forgetRecent(path: string): Promise<void> {
  try {
    set({ workspaces: await forgetAppWorkspace(path), error: null });
  } catch (cause) {
    set({ error: describe(cause) });
  }
}

/** The workspace the view shows, and those to switch to. */
export function useWorkspaces(): State {
  return store.useValue();
}

/** While `waiting`, read the workspaces again every second, so one opened from a session or another view comes up. */
export function useWorkspaceWait(waiting: boolean) {
  useEffect(() => {
    if (!waiting) {
      return;
    }
    return poll(refreshWorkspaces);
  }, [waiting]);
}
