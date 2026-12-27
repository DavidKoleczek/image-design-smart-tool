import { useEffect, useState } from "react";

import { readReference } from "@/api/references";
import { movedFile } from "@/features/images/lib/images";
import { describe } from "@/lib/errors";
import { onRenamed, rekey } from "@/lib/renames";
import { onWorkspaceReset } from "@/lib/store";

const THUMBS_KEPT = 400;
const thumbs = new Map<string, Promise<string>>();

onWorkspaceReset(() => {
  thumbs.clear();
});

onRenamed((from, to) => {
  rekey(thumbs, (path) => movedFile(path, from, to));
});

export function readThumb(path: string): Promise<string> {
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
