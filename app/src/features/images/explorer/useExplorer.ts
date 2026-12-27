import { useCallback, useState } from "react";

import {
  canLandIn,
  folderAtPath,
  folderByPath,
  isPathFixed,
  movablePaths,
  planTransfers,
  projectTree,
  resolveKeptName,
  resolveNewFolderPath,
  type Editing,
  type View,
} from "@/features/images/explorer/explorerModel";
import type { Dropped } from "@/features/images/lib/drops";
import {
  all,
  moved,
  NOTHING,
  only,
  ranged,
  showing,
  toggled,
  type Selection,
} from "@/features/images/lib/selection";
import type { Entry, Row } from "@/features/images/lib/tree";
import { movedPath, within } from "@/lib/paths";

export type { Editing, View };

/** What was cut or copied, to be pasted somewhere. */
type Clip = { paths: string[]; cut: boolean };

/**
 * A file tree as a file manager has it: what shows, what is selected, the name being typed, and what was cut or
 * copied. It changes nothing itself. What the person does is reported, and shows once the entries given have it.
 */
export function useExplorer({
  entries,
  every = entries,
  view,
  changed,
  current,
  closed,
  fixed,
  keeps = null,
  onOpen,
  onOpenTab,
  onToggle,
  onMove,
  onCopy,
  onNewFolder,
  onDelete,
  onFiles,
}: {
  /** The files, and the folders, which need not have a file in them. A file's folders need not be listed. */
  entries: Entry[];
  /** Everything there is, when `entries` is only some of it, so a name is known to be taken though it does not show. */
  every?: Entry[];
  view: View;
  /** When each file last changed, to list the latest first; left out, everything is in name order. */
  changed?: (file: string) => number;
  /** The file in view, which the selection goes to when something else brings another into view; none clears it. */
  current: string | null;
  /** The folders that are closed. */
  closed: ReadonlySet<string>;
  /** The files that cannot be renamed, moved, cut, or copied for now, nor a folder one of them is in. */
  fixed: ReadonlySet<string>;
  /** A folder the grid shows whatever is in it, as while a new file is described there. */
  keeps?: string | null;
  /** A file was picked alone, by a click, an arrow, or Enter. */
  onOpen: (path: string) => void;
  /** A file was asked to open in a tab of its own, by a double click or a middle click. */
  onOpenTab: (path: string) => void;
  onToggle: (folder: string, open: boolean) => void;
  /** An entry was given another name, or put in another folder. `to` is free: a name that was taken has a number. */
  onMove: (from: string, to: string, folder: boolean) => void;
  /** An entry was copied to `to`, which is free. A folder is copied with everything in it. */
  onCopy: (from: string, to: string, folder: boolean) => void;
  onNewFolder: (path: string) => void;
  onDelete: (entries: Entry[]) => void;
  /** Files from outside were dropped on a folder, "" for the top. */
  onFiles: (dropped: Dropped, folder: string) => void;
}) {
  const [kept, setKept] = useState<Selection>(() =>
    current === null ? NOTHING : only(current),
  );
  const [followed, setFollowed] = useState(current);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [clip, setClip] = useState<Clip | null>(null);
  if (current !== followed) {
    setFollowed(current);
    // With no file in view, as while a new one is described, nothing that is there shows as picked.
    if (current === null) {
      setKept(NOTHING);
    } else if (!kept.paths.has(current)) {
      setKept(only(current));
    }
  }

  // Stable, since whoever tells the tree of a move subscribes with it.
  const follow = useCallback((from: string, to: string) => {
    const after = (path: string) => movedPath(path, from, to);
    setKept((before) => moved(before, from, to));
    setEditing((before) => before && { ...before, path: after(before.path) });
    setClip(
      (before) => before && { ...before, paths: before.paths.map(after) },
    );
  }, []);

  const { folders, sections, rows, order, byPath, kinds, taken } = projectTree({
    entries,
    every,
    view,
    changed,
    closed,
    editing,
    keeps,
  });
  const selection = showing(kept, order);

  const isFixed = (path: string) => isPathFixed(path, fixed);
  const folderAt = (path: string) => folderAtPath(path, kinds);
  const folderBy = (beside?: string) =>
    folderByPath(beside, selection.lead, kinds);

  /** Pick a file alone, which also brings it into view. A folder is only selected. */
  const pick = (path: string) => {
    setKept(only(path));
    if (byPath.get(path)?.folder === false) {
      onOpen(path);
    }
  };

  const toggle = (path: string) => {
    const row = byPath.get(path);
    if (row?.folder) {
      onToggle(path, !row.open);
    }
  };

  /** Move the entries into the folder, or copy them there. Each takes a number where its name is taken. */
  const putInto = (paths: string[], folder: string, copy: boolean) => {
    const planned = planTransfers({
      paths,
      folder,
      copy,
      kinds,
      taken,
      fixed,
    });
    if (planned.length === 0) {
      return;
    }
    for (const transfer of planned) {
      (copy ? onCopy : onMove)(transfer.from, transfer.to, transfer.folder);
    }
    // What was put somewhere is what is selected there, so a closed folder it went into opens to show it.
    if (byPath.get(folder)?.open === false) {
      onToggle(folder, true);
    }
    const put = planned.map((transfer) => transfer.to);
    setKept({ paths: new Set(put), anchor: put[0], lead: put[put.length - 1] });
  };

  return {
    view,
    /** The path of every folder but the top, showing or not. */
    folders,
    /** The folders the grid shows from the top down, each with the files in it. */
    sections,
    /** What shows, from top to bottom. */
    rows,
    order,
    selection,
    editing,
    row: (path: string): Row | undefined => byPath.get(path),
    /** The folder the selection is in, as a new file goes in: a folder picked, or the folder of a file; null for none. */
    here: selection.lead === null ? null : folderBy(),
    select: setKept,
    pick,
    /** Open a file in a tab of its own. */
    openTab(path: string) {
      if (byPath.get(path)?.folder === false) {
        onOpenTab(path);
      }
    },
    toggle,
    folderAt,
    /** A click on an entry, as a file manager takes it with Ctrl or Shift held. */
    click(path: string, held: { toggle: boolean; range: boolean }) {
      if (held.range) {
        setKept(ranged(selection, order, path, held.toggle));
      } else if (held.toggle) {
        setKept(toggled(selection, path));
      } else {
        pick(path);
        toggle(path);
      }
    },
    /** Move to an entry with the keys, or with `extend` stretch the selection to it. */
    go(path: string | null, extend: boolean) {
      if (path === null) {
        return;
      }
      if (extend) {
        setKept(ranged(selection, order, path));
      } else {
        pick(path);
      }
    },
    selectAll: () => setKept(all(selection, order)),
    clear: () => setKept(NOTHING),
    /** Whether the entry can be renamed, moved, cut, or copied now. */
    renames: (path: string) => !isFixed(path),
    /** Start typing another name for an entry, in place. */
    rename(path: string) {
      if (byPath.has(path) && !isFixed(path)) {
        setEditing({ kind: "rename", path });
        if (!selection.paths.has(path)) {
          setKept(only(path));
        }
      }
    },
    /**
     * Show a new folder with its name ready to type. It goes inside `beside` when that is a folder, and beside it
     * when it is a file. Without `beside` it goes by the entry the keys move from, or at the top when there is none.
     */
    newFolder(beside?: string) {
      const parent = folderBy(beside);
      if (byPath.get(parent)?.open === false) {
        onToggle(parent, true);
      }
      const path = resolveNewFolderPath(parent, taken);
      setEditing({ kind: "new", path });
      setKept(only(path));
    },
    /**
     * Keep the name typed, and return the path the entry has with it. A name that is taken takes a number. An empty
     * name, or the name it has, leaves an entry as it is, and a new folder with the name it was shown under.
     */
    keep(typed: string): string | null {
      if (editing === null) {
        return null;
      }
      setEditing(null);
      const resolved = resolveKeptName(editing, typed, byPath, taken);
      if (resolved.kind === "new") {
        onNewFolder(resolved.path);
        setKept(only(resolved.path));
        return resolved.path;
      }
      if (resolved.kind === "unchanged") {
        return resolved.path;
      }
      onMove(resolved.from, resolved.to, resolved.folder);
      setKept(moved(selection, resolved.from, resolved.to));
      return resolved.to;
    },
    /** Put the old name back, or drop the new folder. */
    drop() {
      setEditing(null);
    },
    /** Delete was asked for, of everything selected. */
    remove() {
      const picked = rows.filter((row) => selection.paths.has(row.path));
      if (picked.length > 0) {
        onDelete(picked.map(({ path, folder }) => ({ path, folder })));
      }
    },
    /** What a drag that starts on the entry takes with it: the selection when the entry is in it, else the entry. */
    take: (path: string) => movablePaths(order, selection, fixed, path),
    /** Whether any of the entries would go anywhere, dropped into the folder. */
    allows: (paths: string[], folder: string, copy: boolean) =>
      paths.some((path) => canLandIn(path, folder, copy, kinds)),
    putInto,
    /** Open the entry when it is a closed folder, as when something is held over it. */
    hold(path: string) {
      const row = byPath.get(path);
      if (row?.folder && !row.open) {
        onToggle(path, true);
      }
    },
    /** Cut the selection, to be moved where it is pasted, or copy it, to be copied there. */
    clip(cut: boolean) {
      const paths = movablePaths(order, selection, fixed);
      if (paths.length > 0) {
        setClip({ paths, cut });
      }
    },
    /** Whether the entry was cut, or is in a folder that was, and waits to be pasted. */
    isCut: (path: string) =>
      clip !== null &&
      clip.cut &&
      clip.paths.some((each) => within(path, each)),
    /** Forget what was cut. Says whether anything was. */
    uncut() {
      if (clip?.cut) {
        setClip(null);
        return true;
      }
      return false;
    },
    /** Whether there is something to paste. */
    pastes: clip !== null && clip.paths.some((path) => kinds.has(path)),
    /**
     * Paste what was cut or copied into the folder `beside` is or is in, or without it by the entry the keys move
     * from, or at the top. What was cut is moved, once. What was copied can be pasted again.
     */
    paste(beside?: string) {
      if (clip === null) {
        return;
      }
      putInto(clip.paths, folderBy(beside), !clip.cut);
      if (clip.cut) {
        setClip(null);
      }
    },
    /** Files from outside were dropped on the folder. */
    bring: onFiles,
    /** What was at `from` is at `to` now, so what is selected, cut, or copied, and a name being typed, stay with it. */
    follow,
  };
}

export type Explorer = ReturnType<typeof useExplorer>;
