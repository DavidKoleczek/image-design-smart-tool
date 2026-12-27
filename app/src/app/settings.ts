import { useSyncExternalStore } from "react";

import type { AppSettings, DialogSize } from "@/api/types";
import { readAppSettings, saveAppSettings } from "@/api/workspace";
import { keep } from "@/lib/kept";
import { setThemePreference } from "@/lib/theme";

/** `AppSettings()` in schemas.py, for when they cannot be read. */
export const DEFAULT_SETTINGS: AppSettings = {
  theme: "system",
  images_view: "details",
  images_sort: "name",
  advanced: false,
  wide: {
    images: { size: null, open: true },
    request: { size: null, open: true },
  },
  medium: {
    images: { size: null, open: true },
    request: { size: null, open: true },
  },
  dialogs: {},
};

const store = keep<AppSettings>({
  initial: DEFAULT_SETTINGS,
  read: readAppSettings,
  save: saveAppSettings,
  what: "the settings",
  onChange: (settings) => setThemePreference(settings.theme),
});

/** Read the person's settings, before the view first paints so it opens in their theme and layout. */
export const loadSettings = store.load;

/** Change the settings at once, and save them once the person stops changing them. */
export const updateSettings = store.update;

/** Keep the size the person gave the dialog named `name`; null for its own. */
export function keepDialogSize(name: string, size: DialogSize | null) {
  updateSettings((current) => {
    const dialogs = { ...current.dialogs };
    if (size === null) {
      delete dialogs[name];
    } else {
      dialogs[name] = size;
    }
    return { ...current, dialogs };
  });
}

// Another app open on this machine may have changed them, which shows here once this one gets focus.
window.addEventListener("focus", () => void store.load());

/** Put every pane back to its default size, open, and every dialog back to its own size. */
export function resetLayout() {
  updateSettings((current) => ({
    ...current,
    wide: DEFAULT_SETTINGS.wide,
    medium: DEFAULT_SETTINGS.medium,
    dialogs: DEFAULT_SETTINGS.dialogs,
  }));
}

export function useSettings(): { settings: AppSettings; error: string | null } {
  const { value, error } = useSyncExternalStore(
    store.subscribe,
    store.snapshot,
  );
  return { settings: value, error };
}
