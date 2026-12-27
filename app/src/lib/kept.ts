import { describe } from "@/lib/errors";
import { whileAnswered } from "@/lib/online";

const SAVE_DELAY_MS = 400;

export type Kept<Value> = { value: Value; error: string | null };

/**
 * Something the server keeps for the person: it changes here at once, is saved once they stop changing it, and is read
 * again when asked, unless a change is on its way out.
 */
export function keep<Value>(options: {
  initial: Value;
  read: () => Promise<Value>;
  save: (value: Value) => Promise<Value>;
  /** Names it in the notice when it cannot be saved, such as "the settings". */
  what: string;
  /** Called with each value as it takes effect. */
  onChange?: (value: Value) => void;
}) {
  const listeners = new Set<() => void>();
  let state: Kept<Value> = { value: options.initial, error: null };
  let timer: ReturnType<typeof setTimeout> | undefined;
  // Changed here and not yet saved, or being saved: a read meanwhile would undo the change.
  let unsaved = false;
  let saving = 0;
  let lastSave: Promise<void> = Promise.resolve();
  // Counts the times the server came to keep it somewhere else, so an answer from the place before is dropped.
  let place = 0;

  const set = (next: Kept<Value>) => {
    state = next;
    options.onChange?.(next.value);
    for (const listener of listeners) {
      listener();
    }
  };

  const load = async () => {
    const asked = place;
    try {
      const value = await options.read();
      if (!unsaved && saving === 0 && asked === place) {
        set({ ...state, value });
      }
    } catch {
      // What shows stands in until the next read.
    }
  };

  const save = async () => {
    // A save that waited behind another finds that one sent this change too.
    if (!unsaved) {
      return;
    }
    const at = place;
    unsaved = false;
    saving += 1;
    try {
      await options.save(state.value);
      if (at === place && state.error) {
        set({ ...state, error: null });
      }
    } catch (cause) {
      if (at === place) {
        set({
          ...state,
          error: `Could not save ${options.what}. ${describe(cause)}`,
        });
      }
    } finally {
      // One for the place before was forgotten with it, so it holds back no read of this one.
      if (at === place) {
        saving -= 1;
      }
    }
  };

  /** Save after the save on its way, which may be waiting for the server, so an older value never lands last. */
  const queueSave = () => {
    const at = place;
    lastSave = lastSave.then(() => (at === place ? save() : undefined));
  };

  // A change made just before the view goes away is saved now rather than lost with the timer.
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden" && unsaved) {
      clearTimeout(timer);
      queueSave();
    }
  });

  return {
    load,
    /** Change it at once, and save it once the person stops changing it. */
    update(change: (current: Value) => Value) {
      set({ ...state, value: change(state.value) });
      unsaved = true;
      clearTimeout(timer);
      timer = setTimeout(queueSave, SAVE_DELAY_MS);
    },
    /**
     * Save a change still waiting now, and wait until the server has it, for a call that goes by what is kept. It
     * fails while the server does not answer, though the change is still saved once it does.
     */
    async flush() {
      if (unsaved) {
        clearTimeout(timer);
        queueSave();
      }
      await whileAnswered(lastSave);
    },
    /**
     * Forget it, as once the server keeps it somewhere else, until it is read from there. A change not yet saved was
     * for the place before, and is dropped.
     */
    forget() {
      clearTimeout(timer);
      unsaved = false;
      saving = 0;
      place += 1;
      lastSave = Promise.resolve();
      set({ value: options.initial, error: null });
    },
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    snapshot: () => state,
  };
}
