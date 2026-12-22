import { useEffect, useState, useSyncExternalStore } from "react";

import {
  keepReference,
  readReference,
  type ImageSummary,
  type ImageVersion,
  type ReferenceEntry,
  type SentReference,
} from "@/lib/api";
import { maskPng, maskRevision } from "@/lib/canvas";
import { describe } from "@/lib/errors";
import { fileOf, movedFile } from "@/lib/images";
import { baseName, movedPath, splitName } from "@/lib/paths";
import { onGone, onRenamed, rekey } from "@/lib/renames";
import { updateAppState } from "@/lib/state";
import { newUploadId, thumbOf, uploadFile } from "@/lib/uploads";

/** An image a request sends along without editing it. */
export type Reference = {
  /** Its own in the list it is in. */
  id: string;
  name: string;
  /** For a file on the machine the app runs on that the app offers: its path there. */
  path: string | null;
  /** For a file dropped or pasted into the view: the upload that holds it. */
  upload: string | null;
  /** For an upload: a small copy made here, and the file to show large, since the server has none to give. */
  thumb: string | null;
  file: File | null;
  /** Whether an upload has arrived; a path is always ready. */
  state: "ready" | "uploading" | "failed";
};

const THUMBS_KEPT = 400;
const NONE: Reference[] = [];

const listeners = new Set<() => void>();
// The references of the request being written for each image, and for the new image, kept for the session.
const lists = new Map<string, Reference[]>();
const thumbs = new Map<string, Promise<string>>();
let made = 0;

function emit() {
  for (const listener of listeners) {
    listener();
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function set(key: string, references: Reference[]) {
  if (references.length === 0) {
    lists.delete(key);
  } else {
    lists.set(key, references);
  }
  emit();
}

function newId(): string {
  made += 1;
  return `reference-${made}`;
}

export function useReferences(key: string): Reference[] {
  return useSyncExternalStore(subscribe, () => lists.get(key) ?? NONE);
}

export function referencesOf(key: string): Reference[] {
  return lists.get(key) ?? NONE;
}

/** The entry as a reference. */
function ofEntry(entry: { name: string; path: string }): Reference {
  return {
    id: newId(),
    name: entry.name,
    path: entry.path,
    upload: null,
    thumb: null,
    file: null,
    state: "ready",
  };
}

/**
 * A version kept for an image, as a reference named after the image and the version, as the app names it once used.
 */
export function versionEntry(
  image: ImageSummary,
  version: ImageVersion,
): ReferenceEntry {
  const [stem] = splitName(baseName(image.name));
  const [, extension] = splitName(fileName(version.file));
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

/** Add files the app offers to a request's references, up to `room` in all, each path once. */
export function addEntries(
  key: string,
  entries: { name: string; path: string }[],
  room: number,
) {
  const current = referencesOf(key);
  const fresh = entries.filter(
    (entry, index) =>
      !current.some((reference) => reference.path === entry.path) &&
      entries.findIndex((other) => other.path === entry.path) === index,
  );
  const taken = fresh.slice(0, Math.max(0, room - current.length));
  if (taken.length > 0) {
    set(key, [...current, ...taken.map(ofEntry)]);
  }
}

/** Take a file the app offers out of a request's references, or put it in when it is not there. */
export function toggleEntry(
  key: string,
  entry: { name: string; path: string },
  room: number,
) {
  const current = referencesOf(key);
  if (current.some((reference) => reference.path === entry.path)) {
    set(
      key,
      current.filter((reference) => reference.path !== entry.path),
    );
  } else {
    addEntries(key, [entry], room);
  }
}

export function removeReference(key: string, id: string) {
  set(
    key,
    referencesOf(key).filter((reference) => reference.id !== id),
  );
}

/** Move a reference to another place in the order, which is how the prompt names them. */
export function moveReference(key: string, id: string, index: number) {
  const references = referencesOf(key).slice();
  const at = references.findIndex((reference) => reference.id === id);
  const target = Math.min(references.length - 1, Math.max(0, index));
  if (at < 0 || at === target) {
    return;
  }
  references.splice(target, 0, references.splice(at, 1)[0]);
  set(key, references);
}

export function clearReferences(key: string) {
  set(key, []);
}

/** Change a reference wherever it is listed, since an upload ends long after it was added. */
function changeReference(id: string, change: Partial<Reference>) {
  for (const [key, references] of lists) {
    if (references.some((reference) => reference.id === id)) {
      set(
        key,
        references.map((reference) =>
          reference.id === id ? { ...reference, ...change } : reference,
        ),
      );
      return;
    }
  }
}

/**
 * Once a request has started, point each upload it took at where the server offers it from now, which is the run's
 * own copy: the upload itself is cleared.
 */
export function settleReferences(
  key: string,
  sent: Reference[],
  paths: string[],
) {
  if (sent.length !== paths.length) {
    return;
  }
  const now = new Map(
    sent.map((reference, index) => [reference.id, paths[index]]),
  );
  set(
    key,
    referencesOf(key).map((reference) =>
      reference.upload !== null && now.has(reference.id)
        ? { ...reference, upload: null, path: now.get(reference.id) ?? null }
        : reference,
    ),
  );
}

/** A reference as `ImageViewer` shows it large: by its path, or for an upload, which has none, by its id. */
export function viewedReference(reference: Reference): {
  path: string;
  name: string;
  file: File | null;
} {
  const { id, name, path, file } = reference;
  return path === null ? { path: id, name, file } : { path, name, file: null };
}

/** The references as a request names them. */
export function sentReferences(references: Reference[]): SentReference[] {
  return references.map((reference) =>
    reference.upload !== null
      ? { upload: reference.upload }
      : { path: reference.path ?? "" },
  );
}

// The mask last sent up for each image, and which painting of it that was, so the same one is not sent twice.
const sentMasks = new Map<string, { revision: number; upload: string }>();

/**
 * Forget the references of the requests being written, for a workspace shown next, whose images are others under the
 * same names. What is known of a file by its path stays, since a path names the same file in any workspace.
 */
export function forgetReferences() {
  lists.clear();
  sentMasks.clear();
  emit();
}

// A request's references stay with its image, and a reference that is an image of the directory stays that image.
onRenamed((from, to) => {
  const named = (name: string) => movedPath(name, from, to);
  const filed = (path: string) => movedFile(path, from, to);
  rekey(sentMasks, named);
  rekey(thumbs, filed);
  rekey(known, filed);
  let moved = rekey(lists, named);
  for (const [key, references] of lists) {
    if (references.some(({ path }) => path !== null && filed(path) !== path)) {
      moved = true;
      lists.set(
        key,
        references.map((reference) =>
          reference.path !== null && filed(reference.path) !== reference.path
            ? {
                ...reference,
                name: named(reference.name),
                path: filed(reference.path),
              }
            : reference,
        ),
      );
    }
  }
  if (moved) {
    emit();
  }
});

// An image that was deleted is no longer a reference of any request, since it could not be sent.
onGone((name) => {
  const path = fileOf(name);
  for (const [key, references] of lists) {
    if (references.some((reference) => reference.path === path)) {
      set(
        key,
        references.filter((reference) => reference.path !== path),
      );
    }
  }
});

/**
 * Send up the mask painted on the image named `name`, which is `width` by `height`, and return the upload that holds
 * it with the mask itself as a data URL; null when nothing is painted.
 */
export async function uploadMask(
  name: string,
  width: number,
  height: number,
): Promise<{ upload: string; url: string } | null> {
  const url = maskPng(name, width, height);
  if (url === null) {
    return null;
  }
  const revision = maskRevision(name);
  const sent = sentMasks.get(name);
  if (sent && sent.revision === revision) {
    return { upload: sent.upload, url };
  }
  const upload = newUploadId();
  await uploadFile(upload, "mask.png", dataBytes(url));
  sentMasks.set(name, { revision, upload });
  return { upload, url };
}

/** The bytes of a `data:` URL's base64. */
export function dataBytes(url: string): Uint8Array {
  const binary = atob(url.slice(url.indexOf(",") + 1));
  const bytes = new Uint8Array(binary.length);
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index);
  }
  return bytes;
}

function named(file: File): string {
  const name = file.name.replaceAll("\\", "/").split("/").pop() ?? "";
  return name.trim() || `pasted.${file.type.split("/")[1] ?? "png"}`;
}

/**
 * Add image files dropped or pasted into the view to a request's references, up to `room` in all. Each shows at once
 * and goes up in the background.
 */
export function addFiles(key: string, files: File[], room: number) {
  const images = files.filter((file) => file.type.startsWith("image/"));
  const taken = images.slice(0, Math.max(0, room - referencesOf(key).length));
  for (const file of taken) {
    const reference: Reference = {
      id: newId(),
      name: named(file),
      path: null,
      upload: newUploadId(),
      thumb: null,
      file,
      state: "uploading",
    };
    set(key, [...referencesOf(key), reference]);
    void thumbOf(file).then(
      (thumb) => thumb && changeReference(reference.id, { thumb }),
    );
    void file
      .arrayBuffer()
      .then((buffer) =>
        uploadFile(
          reference.upload as string,
          reference.name,
          new Uint8Array(buffer),
        ),
      )
      .then(
        () => changeReference(reference.id, { state: "ready" }),
        () => changeReference(reference.id, { state: "failed" }),
      );
  }
}

/** The image files of a drop or a paste. */
export function imageFiles(transfer: DataTransfer | null): File[] {
  return [...(transfer?.files ?? [])].filter((file) =>
    file.type.startsWith("image/"),
  );
}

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

// What is known of each file the app offered, by its path, so a pin shows its name and size without asking again.
const known = new Map<string, ReferenceEntry>();

export function rememberEntries(entries: ReferenceEntry[]) {
  for (const entry of entries) {
    known.set(entry.path, entry);
  }
}

/** The last part of a path on the machine the app runs on, whichever way its slashes lean. */
export function fileName(path: string): string {
  const trimmed = path.replace(/[\\/]+$/, "");
  return trimmed.slice(
    Math.max(trimmed.lastIndexOf("/"), trimmed.lastIndexOf("\\")) + 1,
  );
}

/** The file at `path` as the app offered it, or by its name alone when it was never listed here. */
export function entryOf(path: string): ReferenceEntry {
  return (
    known.get(path) ?? {
      name: fileName(path),
      path,
      width: null,
      height: null,
    }
  );
}

function readThumb(path: string): Promise<string> {
  let reading = thumbs.get(path);
  if (!reading) {
    if (thumbs.size >= THUMBS_KEPT) {
      thumbs.clear();
    }
    const read = readReference(path);
    reading = read;
    thumbs.set(path, read);
    // A failed read is tried again next time.
    read.catch(() => thumbs.get(path) === read && thumbs.delete(path));
  }
  return reading;
}

/** A small copy of the file at `path` that the app offers as a reference, as a data URL, once it is read. */
export function useThumb(path: string | null): {
  url: string | null;
  error: string | null;
} {
  const [read, setRead] = useState<{
    path: string;
    url: string | null;
    error: string | null;
  } | null>(null);
  useEffect(() => {
    if (path === null) {
      return;
    }
    let current = true;
    readThumb(path).then(
      (url) => current && setRead({ path, url, error: null }),
      (cause: unknown) =>
        current && setRead({ path, url: null, error: describe(cause) }),
    );
    return () => {
      current = false;
    };
  }, [path]);
  return read && read.path === path
    ? { url: read.url, error: read.error }
    : { url: null, error: null };
}
