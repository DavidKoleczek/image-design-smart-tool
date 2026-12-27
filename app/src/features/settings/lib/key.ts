import { clearOpenAIKey, enterOpenAIKey, readOpenAIKey } from "@/api/providers";
import type { OpenAIKeyStatus } from "@/api/types";
import { loadMethods } from "@/features/request/lib/models";
import { createStore } from "@/lib/store";

type KeyState = {
  /** Whether the dialog about the key shows. */
  open: boolean;
  /** Where the key comes from; null until it is read. The key itself never reaches the view. */
  status: OpenAIKeyStatus | null;
};

const store = createStore<KeyState>({ open: false, status: null });

export function useKey(): KeyState {
  return store.useValue();
}

/** Read where the OpenAI API key comes from on the machine the server runs on. */
export async function loadKey() {
  try {
    const status = await readOpenAIKey();
    store.update((current) => ({ ...current, status }));
  } catch {
    // What shows stands in until the next read.
  }
}

export function openKeyDialog() {
  store.update((current) => ({ ...current, open: true }));
  void loadKey();
}

export function closeKeyDialog() {
  store.update((current) => ({ ...current, open: false }));
}

/**
 * Have the person type the key into a window on the machine the server runs on, which saves it there. Returns whether
 * they entered one. What the models can do is read again, since a key sets the OpenAI API up.
 */
export async function enterKey(): Promise<boolean> {
  const { entered, ...status } = await enterOpenAIKey();
  store.update((current) => ({ ...current, status }));
  await loadMethods();
  return entered;
}

/** Forget the saved key. */
export async function clearKey(): Promise<void> {
  const status = await clearOpenAIKey();
  store.update((current) => ({ ...current, status }));
  await loadMethods();
}
