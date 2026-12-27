import { useSyncExternalStore } from "react";

import type { SentReference } from "@/api/types";
import { fileOf, movedFile } from "@/features/images/lib/images";
import { onceAnswered } from "@/lib/online";
import { movedPath } from "@/lib/paths";
import { onGone, onRenamed, rekey } from "@/lib/renames";
import { onWorkspaceReset } from "@/lib/store";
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

const NONE: Reference[] = [];

const listeners = new Set<() => void>();
// The references of the request being written for each image, and for the new image, kept for the session.
const lists = new Map<string, Reference[]>();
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
export function changeReference(id: string, change: Partial<Reference>) {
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
    const upload = newUploadId();
    const reference: Reference = {
      id: newId(),
      name: named(file),
      path: null,
      upload,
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
        onceAnswered(() =>
          uploadFile(upload, reference.name, new Uint8Array(buffer)),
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

onWorkspaceReset(() => {
  lists.clear();
  emit();
});

// A request's references stay with its image, and a reference that is an image of the directory stays that image.
onRenamed((from, to) => {
  const movedName = (name: string) => movedPath(name, from, to);
  const filed = (path: string) => movedFile(path, from, to);
  let moved = rekey(lists, movedName);
  for (const [key, references] of lists) {
    if (references.some(({ path }) => path !== null && filed(path) !== path)) {
      moved = true;
      lists.set(
        key,
        references.map((reference) =>
          reference.path !== null && filed(reference.path) !== reference.path
            ? {
                ...reference,
                name: movedName(reference.name),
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
