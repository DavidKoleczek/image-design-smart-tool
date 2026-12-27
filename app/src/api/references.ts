import {
  DIALOG_TIMEOUT_MS,
  readBlobResource,
  structuredFrom,
} from "@/api/client";
import type {
  ReferenceEntry,
  ReferenceFolderPage,
  ReferenceLibrary,
} from "@/api/types";

const REFERENCE_PREFIX = "image-design://references/";
const REFERENCE_FILE_PREFIX = "image-design://reference-files/";

function readReferenceAt(prefix: string, path: string): Promise<string> {
  return readBlobResource(`${prefix}${encodeURIComponent(path)}`, "image/webp");
}

/** A small copy of an image the app offers as a reference, by its path on the machine the app runs on. */
export function readReference(path: string): Promise<string> {
  return readReferenceAt(REFERENCE_PREFIX, path);
}

/** An image the app offers as a reference as a request sends it, to show it large. */
export function readReferenceFile(path: string): Promise<string> {
  return readReferenceAt(REFERENCE_FILE_PREFIX, path);
}

/** Send a piece of a file for a request or an import to take, and learn how much of the file has arrived. */
export async function uploadPiece(
  upload: string,
  name: string,
  offset: number,
  data: string,
): Promise<number> {
  const structured = await structuredFrom("upload_file", {
    upload,
    name,
    offset,
    data,
  });
  return structured.received as number;
}

/** What the person pinned, and what requests sent from the app were given before. */
export async function readReferenceLibrary(): Promise<ReferenceLibrary> {
  return (await structuredFrom(
    "read_reference_library",
    {},
  )) as ReferenceLibrary;
}

/** A page of the images in a folder pinned to show its files and in the folders in it, from `after` when given. */
export async function listReferenceFolder(
  path: string,
  after: string | null,
): Promise<ReferenceFolderPage> {
  return (await structuredFrom(
    "list_reference_folder",
    after === null ? { path } : { path, after },
  )) as ReferenceFolderPage;
}

/** Ask the person for image files in their platform's file dialog, opened in `folder` when given. */
export async function chooseReferenceFiles(
  folder: string | null,
): Promise<ReferenceEntry[]> {
  const structured = await structuredFrom(
    "choose_reference_files",
    folder === null ? {} : { folder },
    DIALOG_TIMEOUT_MS,
  );
  return structured.entries as ReferenceEntry[];
}

/** Ask the person for a folder to pin in their platform's folder dialog; null when they cancel. */
export async function chooseReferenceFolder(): Promise<string | null> {
  const structured = await structuredFrom(
    "choose_reference_folder",
    {},
    DIALOG_TIMEOUT_MS,
  );
  return structured.path as string | null;
}

/** Keep an uploaded image with the app's state, so it can be pinned. */
export async function keepReference(upload: string): Promise<ReferenceEntry> {
  return (await structuredFrom("keep_reference", {
    upload,
  })) as ReferenceEntry;
}
