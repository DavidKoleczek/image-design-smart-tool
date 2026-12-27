import { keepReference } from "@/api/references";
import type { ImageSummary, ImageVersion, ReferenceEntry } from "@/api/types";
import { updateAppState } from "@/app/state";
import { movedFile } from "@/features/images/lib/images";
import {
  changeReference,
  type Reference,
} from "@/features/references/lib/store";
import { baseName, osBaseName, splitName } from "@/lib/paths";
import { onRenamed, rekey } from "@/lib/renames";
import { onWorkspaceReset } from "@/lib/store";

// What is known of each file the app offered, by its path, so a pin shows its name and size without asking again.
const known = new Map<string, ReferenceEntry>();

onWorkspaceReset(() => {
  known.clear();
});

onRenamed((from, to) => {
  rekey(known, (path) => movedFile(path, from, to));
});

function setPins(change: (pins: string[]) => string[]) {
  updateAppState((current) => ({ ...current, pins: change(current.pins) }));
}

/** Pin a file the app offers, so it is found under Pinned, or unpin it. */
export function togglePin(path: string) {
  setPins((pins) =>
    pins.includes(path) ? pins.filter((pin) => pin !== path) : [path, ...pins],
  );
}

/**
 * Pin a reference, or unpin it. An upload has no path to pin, so the server first keeps a copy with the app's state,
 * and the reference is that copy from then on.
 */
export async function togglePinned(reference: Reference): Promise<void> {
  if (reference.path !== null) {
    togglePin(reference.path);
    return;
  }
  if (reference.upload === null || reference.state !== "ready") {
    return;
  }
  const kept = await keepReference(reference.upload);
  rememberEntries([kept]);
  setPins((pins) => [kept.path, ...pins]);
  changeReference(reference.id, { path: kept.path, upload: null });
}

export function rememberEntries(entries: ReferenceEntry[]) {
  for (const entry of entries) {
    known.set(entry.path, entry);
  }
}

/** The file at `path` as the app offered it, or by its name alone when it was never listed here. */
export function entryOf(path: string): ReferenceEntry {
  return (
    known.get(path) ?? {
      name: osBaseName(path),
      path,
      width: null,
      height: null,
    }
  );
}

/**
 * A version kept for an image, as a reference named after the image and the version, as the app names it once used.
 */
export function versionEntry(
  image: ImageSummary,
  version: ImageVersion,
): ReferenceEntry {
  const [stem] = splitName(baseName(image.name));
  const [, extension] = splitName(osBaseName(version.file));
  return {
    name: `${stem}-${version.id}${extension}`,
    path: version.file,
    width: version.width,
    height: version.height,
  };
}

/**
 * Why a version of an image cannot be a reference; null when it can. The version the image's file holds is the image
 * itself, which is offered as that, and the version a request edits, its `edited`, is sent as what it edits.
 */
export function versionBlock(
  image: ImageSummary,
  version: ImageVersion,
  edited: string | null,
): string | null {
  if (version.id === image.current) {
    return `${version.id} is in ${baseName(image.name)}, so add the image itself`;
  }
  return version.id === edited ? `${version.id} is what is being edited` : null;
}
