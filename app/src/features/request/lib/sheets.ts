import { createStore, onWorkspaceReset } from "@/lib/store";

/** The editor of an image call, open over the conversation: filled from a call made before, or written by hand. */
export type Sheet = {
  title: string;
  /** Whether it was filled from a call, so what it holds is not the person's to keep once it closes. */
  filled: boolean;
};

// The editor open now, and what it was opened on, kept as drafts are; another image in view leaves it.
const store = createStore<{ key: string; sheet: Sheet } | null>(null);

/** The editor open on what is kept under `key`; null when it is not open there. */
export function useSheet(key: string): Sheet | null {
  const open = store.useValue();
  return open?.key === key ? open.sheet : null;
}

export function openSheet(key: string, sheet: Sheet) {
  store.set({ key, sheet });
}

export function closeSheet() {
  store.set(null);
}

onWorkspaceReset(closeSheet);
