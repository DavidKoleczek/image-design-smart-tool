import { useEffect } from "react";

import { listImageProviders, signInElevenLabs } from "@/api/providers";
import type { ImageProviderStatus } from "@/api/types";
import { describe } from "@/lib/errors";
import { createStore } from "@/lib/store";

type Read = {
  /** Null until they are read. */
  providers: ImageProviderStatus[] | null;
  signingIn: boolean;
  error: string | null;
};

const store = createStore<Read>({
  providers: null,
  signingIn: false,
  error: null,
});
let reading = false;

/** Read whether the person is signed in to each image provider, which asks the agents' runtimes and takes seconds. */
async function load() {
  if (reading) {
    return;
  }
  reading = true;
  try {
    const providers = await listImageProviders();
    store.update((current) => ({ ...current, providers, error: null }));
  } catch (cause) {
    store.update((current) => ({
      ...current,
      error: `Could not check the sign-ins. ${describe(cause)}`,
    }));
  } finally {
    reading = false;
  }
}

/** Have the person sign in to ElevenLabs, in a window on the machine the server runs on. */
export async function signIn() {
  store.update((current) => ({ ...current, signingIn: true, error: null }));
  try {
    const providers = await signInElevenLabs();
    store.update((current) => ({ ...current, providers }));
  } catch (cause) {
    store.update((current) => ({ ...current, error: describe(cause) }));
  } finally {
    store.update((current) => ({ ...current, signingIn: false }));
  }
}

/** How ElevenLabs stands, read when `wanted` for the first time. */
export function useElevenLabs(wanted: boolean): Omit<Read, "providers"> & {
  /** Null until it is read. */
  signedIn: boolean | null;
} {
  const { providers, ...rest } = store.useValue();
  useEffect(() => {
    if (wanted && store.get().providers === null) {
      void load();
    }
  }, [wanted]);
  const found = providers?.find((each) => each.image_provider === "elevenlabs");
  return { ...rest, signedIn: found?.ready ?? null };
}
