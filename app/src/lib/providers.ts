import { useEffect, useSyncExternalStore } from "react";

import {
  listImageProviders,
  signInElevenLabs,
  type ImageProviderStatus,
} from "@/lib/api";
import { describe } from "@/lib/errors";

type Read = {
  /** Null until they are read. */
  providers: ImageProviderStatus[] | null;
  signingIn: boolean;
  error: string | null;
};

const listeners = new Set<() => void>();
let state: Read = { providers: null, signingIn: false, error: null };
let reading = false;

function set(change: Partial<Read>) {
  state = { ...state, ...change };
  for (const listener of listeners) {
    listener();
  }
}

/** Read whether the person is signed in to each image provider, which asks the agents' runtimes and takes seconds. */
async function load() {
  if (reading) {
    return;
  }
  reading = true;
  try {
    set({ providers: await listImageProviders(), error: null });
  } catch (cause) {
    set({ error: `Could not check the sign-ins. ${describe(cause)}` });
  } finally {
    reading = false;
  }
}

/** Have the person sign in to ElevenLabs, in a window on the machine the server runs on. */
export async function signIn() {
  set({ signingIn: true, error: null });
  try {
    set({ providers: await signInElevenLabs() });
  } catch (cause) {
    set({ error: describe(cause) });
  } finally {
    set({ signingIn: false });
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** How ElevenLabs stands, read when `wanted` for the first time. */
export function useElevenLabs(wanted: boolean): Omit<Read, "providers"> & {
  /** Null until it is read. */
  signedIn: boolean | null;
} {
  const { providers, ...rest } = useSyncExternalStore(subscribe, () => state);
  useEffect(() => {
    if (wanted && state.providers === null) {
      void load();
    }
  }, [wanted]);
  const found = providers?.find((each) => each.image_provider === "elevenlabs");
  return { ...rest, signedIn: found?.ready ?? null };
}
