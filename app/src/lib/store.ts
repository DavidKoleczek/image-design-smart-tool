import { useSyncExternalStore } from "react";

type Listener = () => void;

/** A lightweight external store wired to `useSyncExternalStore`. */
export type Store<T> = {
  get: () => T;
  set: (next: T) => void;
  update: (change: (current: T) => T) => void;
  subscribe: (listener: Listener) => () => void;
  /** Named as a hook, since the React Compiler caches a call to anything that is not. */
  useValue: () => T;
};

export function createStore<T>(initial: T): Store<T> {
  const listeners = new Set<Listener>();
  let value = initial;
  const subscribe = (listener: Listener) => {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  };
  const set = (next: T) => {
    if (Object.is(next, value)) {
      return;
    }
    value = next;
    for (const listener of listeners) {
      listener();
    }
  };
  return {
    get: () => value,
    set,
    update: (change) => set(change(value)),
    subscribe,
    useValue: () => useSyncExternalStore(subscribe, () => value),
  };
}

const workspaceResets = new Set<() => void>();
const workspaceFlushes = new Set<() => Promise<void>>();

/** Register a callback that clears workspace-scoped state when the app switches workspaces. */
export function onWorkspaceReset(reset: () => void) {
  workspaceResets.add(reset);
}

/** Register an async callback that persists pending workspace edits before switching workspaces. */
export function onWorkspaceFlush(flush: () => Promise<void>) {
  workspaceFlushes.add(flush);
}

export function resetWorkspaceStores() {
  for (const reset of workspaceResets) {
    reset();
  }
}

export async function flushWorkspaceStores(): Promise<void> {
  for (const flush of workspaceFlushes) {
    await flush();
  }
}
