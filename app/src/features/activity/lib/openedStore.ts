import { createStore, onWorkspaceReset } from "@/lib/store";

// The blocks of steps the person opened or closed, by the drawing and the block, kept for the session.
const opened = createStore<Record<string, boolean>>({});

/** The blocks of steps the person opened or closed, which keep that until they change it again. */
export function useOpened(): Record<string, boolean> {
  return opened.useValue();
}

export function toggleOpened(key: string, open: boolean) {
  opened.update((current) => ({ ...current, [key]: open }));
}

/** Forget the blocks opened or closed, for a workspace shown next, whose images are others under the same names. */
export function forgetOpened() {
  opened.set({});
}

onWorkspaceReset(forgetOpened);
