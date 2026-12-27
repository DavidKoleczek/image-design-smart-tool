import { useEffect, useMemo, useState } from "react";

import {
  chooseReferenceFiles,
  chooseReferenceFolder,
  listReferenceFolder,
  readReferenceLibrary,
} from "@/api/references";
import type {
  AppFolder,
  FolderReference,
  ImageListing,
  ReferenceEntry,
  ReferenceLibrary as Library,
} from "@/api/types";
import { flushAppState, updateAppState, useAppState } from "@/app/state";
import { folderTree, foldersOf, rowsOf } from "@/features/images/lib/tree";
import {
  entryOf,
  rememberEntries,
  versionBlock,
  versionEntry,
} from "@/features/references/lib/library";
import {
  addEntries,
  toggleEntry,
  type Reference,
} from "@/features/references/lib/store";
import { describe } from "@/lib/errors";
import { onceAnswered } from "@/lib/online";
import { joined, osBaseName } from "@/lib/paths";
import { moved } from "@/lib/reorder";

export const FOLDER = "folder:";
const NONE: ReadonlySet<string> = new Set();

/** What the library shows: one of its own lists, or a pinned folder by its path after `FOLDER`. */
export type Source = string;

/** An entry with where it is in the folders its list has: its path there, with forward slashes. */
type Placed = { entry: ReferenceEntry; at: string };

export function useReferenceLibrary({
  open,
  target,
  references,
  room,
  full,
  listing,
  source,
  edited,
}: {
  open: boolean;
  target: string;
  references: Reference[];
  room: number;
  full: string | null;
  listing: ImageListing | null;
  source: string | null;
  edited: string | null;
}) {
  const { state } = useAppState();
  const [showing, setShowing] = useState<Source>("pinned");
  const [asList, setAsList] = useState(false);
  const [query, setQuery] = useState("");
  const [library, setLibrary] = useState<Library | null>(null);
  const [inFolder, setInFolder] = useState<{
    path: string;
    entries: FolderReference[];
    /** Where its next page starts; null once every image is listed. */
    after: string | null;
  } | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);
  // The folders closed in each source's list, by the source.
  const [closedIn, setClosedIn] = useState<
    ReadonlyMap<Source, ReadonlySet<string>>
  >(new Map());
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    let current = true;
    readReferenceLibrary().then(
      (read) => {
        rememberEntries([...read.pinned, ...read.used]);
        if (current) {
          setLibrary(read);
        }
      },
      (cause: unknown) => current && setError(describe(cause)),
    );
    return () => {
      current = false;
    };
  }, [open]);

  const opened =
    state.folders.find(
      (folder) =>
        folder.shows === "files" && showing === `${FOLDER}${folder.path}`,
    ) ?? null;
  const shows = opened || !showing.startsWith(FOLDER) ? showing : "pinned";
  const openedPath = opened?.path ?? null;

  useEffect(() => {
    if (!open || openedPath === null) {
      return;
    }
    let current = true;
    // The server lists only a folder it knows is pinned, so the pin is saved first.
    onceAnswered(flushAppState)
      .then(() => listReferenceFolder(openedPath, null))
      .then(
        (page) => {
          rememberEntries(page.entries);
          if (current) {
            setInFolder({ path: openedPath, ...page });
          }
        },
        (cause: unknown) => {
          if (current) {
            setError(describe(cause));
            setInFolder({ path: openedPath, entries: [], after: null });
          }
        },
      );
    return () => {
      current = false;
    };
  }, [open, openedPath]);

  const loadMore = async () => {
    if (inFolder === null || inFolder.after === null) {
      return;
    }
    const { path, after } = inFolder;
    setLoadingMore(true);
    try {
      const page = await listReferenceFolder(path, after);
      rememberEntries(page.entries);
      setInFolder((before) =>
        before?.path === path && before.after === after
          ? {
              path,
              entries: [...before.entries, ...page.entries],
              after: page.after,
            }
          : before,
      );
    } catch (cause) {
      setError(describe(cause));
    } finally {
      setLoadingMore(false);
    }
  };

  const here = useMemo(
    () =>
      (listing?.images ?? [])
        .filter((image) => image.sha256 !== null && image.name !== source)
        .map((image) => ({
          name: image.name,
          path: image.path,
          width: image.width,
          height: image.height,
        })),
    [listing, source],
  );
  // Each image's versions show under it, as a folder's images do under the folder.
  const versions = useMemo(
    () =>
      (listing?.images ?? []).flatMap((image) =>
        image.versions
          .filter(
            (version) =>
              versionBlock(
                image,
                version,
                image.name === source ? edited : null,
              ) === null,
          )
          .map((version) => ({
            entry: versionEntry(image, version),
            at: joined(image.name, version.id),
          })),
      ),
    [listing, source, edited],
  );
  // So one of them that is pinned shows under Pinned with its name in the directory and its size.
  useEffect(
    () => rememberEntries([...here, ...versions.map(({ entry }) => entry)]),
    [here, versions],
  );

  const sourcePath =
    listing?.images.find((image) => image.name === source)?.path ?? null;
  const loaded =
    inFolder !== null && inFolder.path === openedPath ? inFolder : null;
  // The images here and a pinned folder's are in folders, which show as the list of your images does.
  const placed: Placed[] | null =
    shows === "here"
      ? here.map((entry) => ({ entry, at: entry.name }))
      : shows === "versions"
        ? versions
        : openedPath !== null
          ? (loaded?.entries ?? []).map((entry) => ({
              entry,
              at: joined(entry.folder, entry.name),
            }))
          : null;
  const items = (
    placed?.map(({ entry }) => entry) ??
    (shows === "pinned" ? state.pins.map(entryOf) : (library?.used ?? []))
  ).filter((entry) => entry.path !== sourcePath);
  const needle = query.trim().toLowerCase();
  // In folders, a search finds what is in a folder of that name too, as in the list of your images.
  const shownPlaced = (placed ?? [])
    .filter(({ entry }) => entry.path !== sourcePath)
    .filter(({ at }) => !needle || at.toLowerCase().includes(needle));
  const shown = placed
    ? shownPlaced.map(({ entry }) => entry)
    : needle
      ? items.filter((entry) => entry.name.toLowerCase().includes(needle))
      : items;
  const title =
    shows === "pinned"
      ? "Pinned"
      : shows === "here"
        ? "Images here"
        : shows === "versions"
          ? "Earlier versions"
          : shows === "used"
            ? "Used before"
            : osBaseName(openedPath ?? "");
  const more = loaded?.after ?? null;
  const empty =
    openedPath !== null && loaded === null
      ? null
      : needle && items.length > 0
        ? `Nothing ${more === null ? "" : "listed so far "}in ${title} matches ${query.trim()}.`
        : shows === "pinned"
          ? "Nothing pinned yet."
          : shows === "here"
            ? "No other images here."
            : shows === "versions"
              ? "No earlier versions here."
              : shows === "used"
                ? "Nothing used here yet."
                : more === null
                  ? `${title} has no images.`
                  : `No images in ${title} so far.`;

  const tree = placed
    ? folderTree(shownPlaced.map(({ at }) => ({ path: at, folder: false })))
    : null;
  const byAt = new Map(shownPlaced.map(({ entry, at }) => [at, entry]));
  const closed = needle ? NONE : (closedIn.get(shows) ?? NONE);
  const rows = tree ? rowsOf(tree, closed) : [];
  const folders = tree ? foldersOf(tree) : [];
  const groups = folders.filter((folder) => folder.files.length > 0);
  const isOpen = (path: string) => !closed.has(path);
  // What the arrows step through once one is shown large: the files in the order they show.
  const order = !tree
    ? shown
    : (asList
        ? rows.filter((row) => !row.folder).map((row) => row.path)
        : groups.flatMap((folder) => (isOpen(folder.path) ? folder.files : []))
      ).flatMap((at) => byAt.get(at) ?? []);
  const nested = tree !== null && tree.folders.length > 0;
  const toggleFolder = (path: string) =>
    setClosedIn((before) => {
      const next = new Set(before.get(shows));
      if (!next.delete(path)) {
        next.add(path);
      }
      return new Map(before).set(shows, next);
    });
  const toggleFolders = (allOpen: boolean) =>
    setClosedIn((before) =>
      new Map(before).set(
        shows,
        new Set(
          allOpen ? [] : folders.map((folder) => folder.path).filter(Boolean),
        ),
      ),
    );

  const picked = new Set(references.map((reference) => reference.path));
  const blockedOf = (entry: ReferenceEntry) =>
    !picked.has(entry.path) && full ? full : null;
  const toggle = (entry: ReferenceEntry) => toggleEntry(target, entry, room);

  const choose = async (folder: string | null) => {
    setError(null);
    try {
      const chosen = await chooseReferenceFiles(folder);
      rememberEntries(chosen);
      addEntries(target, chosen, room);
    } catch (cause) {
      setError(describe(cause));
    }
  };

  const pinFolder = async (kind: AppFolder["shows"]) => {
    setError(null);
    try {
      const path = await chooseReferenceFolder();
      if (path === null) {
        return;
      }
      updateAppState((current) => ({
        ...current,
        folders: [
          ...current.folders.filter((folder) => folder.path !== path),
          { path, shows: kind },
        ],
      }));
      if (kind === "files") {
        setShowing(`${FOLDER}${path}`);
      }
    } catch (cause) {
      setError(describe(cause));
    }
  };

  const unpinFolder = (path: string) =>
    updateAppState((current) => ({
      ...current,
      folders: current.folders.filter((folder) => folder.path !== path),
    }));

  const moveFolder = (path: string, index: number) =>
    updateAppState((current) => ({
      ...current,
      folders: moved(
        current.folders,
        current.folders.findIndex((folder) => folder.path === path),
        index,
      ),
    }));

  return {
    pins: state.pins,
    pinnedFolders: state.folders,
    shows,
    setShowing,
    openedPath,
    asList,
    setAsList,
    query,
    setQuery,
    needle,
    title,
    items,
    shown,
    more,
    empty,
    tree,
    byAt,
    rows,
    groups,
    isOpen,
    order,
    nested,
    loadingMore,
    loadMore,
    error,
    setError,
    picked,
    blockedOf,
    toggle,
    toggleFolder,
    toggleFolders,
    choose,
    pinFolder,
    unpinFolder,
    moveFolder,
  };
}
