import type { Selection } from "@/features/images/lib/selection";
import {
  folderTree,
  foldersOf,
  onlyFolders,
  rowsOf,
  type Entry,
  type Folder,
  type Row,
} from "@/features/images/lib/tree";
import {
  baseName,
  copyName,
  folderOf,
  freeName,
  joined,
  splitName,
  topmost,
  within,
} from "@/lib/paths";

export type View = "details" | "grid";

/** The name being typed in place: an entry's new one, or that of a folder which shows before it is made. */
export type Editing = { kind: "rename" | "new"; path: string };

export type ProjectedTree = {
  /** The path of every folder but the top, showing or not. */
  folders: string[];
  /** The folders the grid shows from the top down, each with the files in it. */
  sections: Folder[];
  /** What shows, from top to bottom. */
  rows: Row[];
  order: string[];
  byPath: ReadonlyMap<string, Row>;
  /** Whether each thing there is is a folder, showing or not. */
  kinds: ReadonlyMap<string, boolean>;
  /** Lower-cased paths currently in use, excluding the one being edited. */
  taken: ReadonlySet<string>;
};

export type TransferPlan = { from: string; to: string; folder: boolean };

export type KeptResolution =
  | { kind: "new"; path: string }
  | { kind: "rename"; from: string; to: string; folder: boolean }
  | { kind: "unchanged"; path: string };

const NEW_FOLDER = "New folder";

/** Project visible entries into the tree, grid sections, flat rows, and path lookup tables. */
export function projectTree({
  entries,
  every,
  view,
  changed,
  closed,
  editing,
  keeps,
}: {
  entries: Entry[];
  every: Entry[];
  view: View;
  changed?: (file: string) => number;
  closed: ReadonlySet<string>;
  editing: Editing | null;
  keeps: string | null;
}): ProjectedTree {
  const root = folderTree(
    editing?.kind === "new"
      ? [...entries, { path: editing.path, folder: true }]
      : entries,
    changed,
  );
  const allFolders = foldersOf(root);
  // Each folder in the grid is headed by its whole path, so one with only folders in it would add nothing but its name.
  const sections = allFolders.filter(
    (folder) => folder.path === keeps || !onlyFolders(folder),
  );
  const rows: Row[] =
    view === "details"
      ? rowsOf(root, closed)
      : sections.flatMap((folder) => [
          ...(folder.path === ""
            ? []
            : [
                {
                  path: folder.path,
                  folder: true,
                  depth: 0,
                  open: !closed.has(folder.path),
                },
              ]),
          ...(closed.has(folder.path) ? [] : folder.files).map((path) => ({
            path,
            folder: false,
            depth: 0,
            open: false,
          })),
        ]);
  const order = rows.map((row) => row.path);
  const byPath = new Map(rows.map((row) => [row.path, row]));
  const kinds = new Map([
    ...every.map((entry) => [entry.path, entry.folder] as const),
    ...allFolders.map((folder) => [folder.path, true] as const),
  ]);
  const taken = new Set(
    [...kinds.keys()]
      .filter((path) => path !== editing?.path)
      .map((path) => path.toLowerCase()),
  );
  return {
    folders: allFolders.map((folder) => folder.path).filter(Boolean),
    sections,
    rows,
    order,
    byPath,
    kinds,
    taken,
  };
}

/** Whether `path`, or any file inside it, is currently locked from moves and renames. */
export function isPathFixed(path: string, fixed: ReadonlySet<string>): boolean {
  return [...fixed].some((file) => within(file, path));
}

/** The folder something put on the entry lands in: a folder itself, and for a file the folder it is in. */
export function folderAtPath(
  path: string,
  kinds: ReadonlyMap<string, boolean>,
): string {
  return kinds.get(path) ? path : folderOf(path);
}

/** The folder a new folder or a paste goes in when none is named: by the entry the keys move from, or the top. */
export function folderByPath(
  beside: string | undefined,
  lead: string | null,
  kinds: ReadonlyMap<string, boolean>,
): string {
  const by = beside ?? lead;
  return by === null || !kinds.has(by) ? "" : folderAtPath(by, kinds);
}

/** Whether the entry would go anywhere, put into the folder. */
export function canLandIn(
  path: string,
  folder: string,
  copy: boolean,
  kinds: ReadonlyMap<string, boolean>,
): boolean {
  // A folder cannot go into itself, or into a folder inside it.
  if (!kinds.has(path) || (kinds.get(path) && within(folder, path))) {
    return false;
  }
  return copy || folderOf(path) !== folder;
}

/** What of the selection, or the entry alone when it is not in it, can be moved or copied now. */
export function movablePaths(
  order: string[],
  selection: Selection,
  fixed: ReadonlySet<string>,
  path?: string,
): string[] {
  const picked =
    path === undefined || selection.paths.has(path)
      ? order.filter((each) => selection.paths.has(each))
      : [path];
  return topmost(picked).filter((each) => !isPathFixed(each, fixed));
}

/** Resolve free destination paths for moving or copying `paths` into `folder`. */
export function planTransfers({
  paths,
  folder,
  copy,
  kinds,
  taken,
  fixed,
}: {
  paths: string[];
  folder: string;
  copy: boolean;
  kinds: ReadonlyMap<string, boolean>;
  taken: ReadonlySet<string>;
  fixed: ReadonlySet<string>;
}): TransferPlan[] {
  const used = new Set(taken);
  const planned: TransferPlan[] = [];
  for (const path of topmost(paths)) {
    if (!canLandIn(path, folder, copy, kinds) || isPathFixed(path, fixed)) {
      continue;
    }
    const isFolder = kinds.get(path) ?? false;
    const name = baseName(path);
    const to = freeName(
      joined(
        folder,
        // Beside what it is a copy of, a copy says that it is one.
        copy && folderOf(path) === folder ? copyName(name, isFolder) : name,
      ),
      isFolder,
      (each) => used.has(each.toLowerCase()),
    );
    used.add(to.toLowerCase());
    planned.push({ from: path, to, folder: isFolder });
  }
  return planned;
}

/** The next free path for a new folder inside `parent`. */
export function resolveNewFolderPath(
  parent: string,
  taken: ReadonlySet<string>,
): string {
  return freeName(joined(parent, NEW_FOLDER), true, (each) =>
    taken.has(each.toLowerCase()),
  );
}

/** Resolve an inline rename or new-folder name to a free target path. */
export function resolveKeptName(
  editing: Editing,
  typed: string,
  byPath: ReadonlyMap<string, Row>,
  taken: ReadonlySet<string>,
): KeptResolution {
  const { path } = editing;
  const free = (wanted: string, folder: boolean) =>
    freeName(joined(folderOf(path), wanted), folder, (each) =>
      taken.has(each.toLowerCase()),
    );
  if (editing.kind === "new") {
    return { kind: "new", path: free(typed.trim() || baseName(path), true) };
  }
  const folder = byPath.get(path)?.folder ?? false;
  const [name, extension] = folder
    ? [baseName(path), ""]
    : splitName(baseName(path));
  if (typed.trim() === "" || typed.trim() === name) {
    return { kind: "unchanged", path };
  }
  return {
    kind: "rename",
    from: path,
    to: free(typed.trim() + extension, folder),
    folder,
  };
}
