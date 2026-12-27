import type { KeyboardEvent, MouseEvent, ReactNode } from "react";

import type { Explorer as Model } from "@/features/images/explorer/useExplorer";
import { stepped } from "@/features/images/lib/selection";
import type { Entry, Row } from "@/features/images/lib/tree";
import { folderOf, within } from "@/lib/paths";

export const INDENT = 16;

/** How the files are drawn, each by its path. Folders are drawn the same everywhere. */
export type Drawing = {
  /** A file's small preview, before its name in a row. */
  icon: (path: string) => ReactNode;
  /** What follows a file's name in its row, at the row's far end. */
  detail: (path: string) => ReactNode;
  /** A file's preview in the grid, over its name. */
  tile: (path: string) => ReactNode;
  /** What goes before a file's name in the grid, such as a mark for its status. */
  mark: (path: string) => ReactNode;
  /**
   * The items of the menu a right click opens: on an entry, which is then in the selection, or with null on the
   * space under the entries.
   */
  menu: (entry: Entry | null) => ReactNode;
};

export type Pending = {
  folder: string;
  label: string;
  icon: ReactNode;
  tile: ReactNode;
};

/** Where a file not there yet goes among the lines: after everything in its folder, while that folder is open. */
export function pendingAt(
  rows: Row[],
  folder: string,
): { at: number; depth: number } | null {
  if (folder === "") {
    return { at: rows.length, depth: 0 };
  }
  const index = rows.findIndex((row) => row.folder && row.path === folder);
  if (index < 0 || !rows[index].open) {
    return null;
  }
  let at = index + 1;
  while (at < rows.length && within(rows[at].path, folder)) {
    at += 1;
  }
  return { at, depth: rows[index].depth + 1 };
}

export function itemOf(list: HTMLElement, path: string): HTMLElement | null {
  return list.querySelector(`[data-path="${CSS.escape(path)}"]`);
}

/**
 * The entry above or below another as they are laid out, for the grid, where the next one in order is beside it.
 * It is the nearest line that way, and in that line whatever is closest across.
 */
export function beside(
  list: HTMLElement,
  path: string,
  down: boolean,
): string | null {
  const from = itemOf(list, path)?.getBoundingClientRect();
  if (!from) {
    return null;
  }
  let best: { path: string; away: number; across: number } | null = null;
  for (const each of list.querySelectorAll<HTMLElement>("[data-path]")) {
    const rect = each.getBoundingClientRect();
    const away = down ? rect.top - from.bottom : from.top - rect.bottom;
    if (away < -1) {
      continue;
    }
    const middle = from.left + from.width / 2;
    const across =
      middle < rect.left
        ? rect.left - middle
        : middle > rect.right
          ? middle - rect.right
          : 0;
    if (
      best === null ||
      away < best.away - 1 ||
      (Math.abs(away - best.away) <= 1 && across < best.across)
    ) {
      best = { path: each.dataset.path ?? "", away, across };
    }
  }
  return best?.path ?? null;
}

/** The entry an event in the tree is for. One from a menu, which React passes up from outside the tree, has none. */
export function entryOf(event: MouseEvent | KeyboardEvent): string | null {
  const target = event.target as HTMLElement;
  return event.currentTarget.contains(target)
    ? (target.closest<HTMLElement>("[data-path]")?.dataset.path ?? null)
    : null;
}

/** Whether an event occurred inside the tree container and outside any inline text input. */
export function inTree(event: MouseEvent | KeyboardEvent): boolean {
  return (
    event.currentTarget.contains(event.target as Node) &&
    (event.target as HTMLElement).closest("input") === null
  );
}

/** Handle keyboard navigation, selection, clipboard, rename, and delete shortcuts inside the explorer tree. */
export function handleExplorerKey(
  event: KeyboardEvent,
  explorer: Model,
  list: HTMLElement | null,
) {
  if (!inTree(event) || event.altKey) {
    return;
  }
  const { selection, order, view } = explorer;
  const lead = selection.lead;
  const command = event.ctrlKey || event.metaKey;
  const at = lead === null ? undefined : explorer.row(lead);
  const grid = view === "grid";
  const step = (by: number) => stepped(selection, order, by);
  const key = command ? `Mod+${event.key}` : event.key;
  switch (key) {
    case "ArrowDown":
    case "ArrowUp": {
      const down = key === "ArrowDown";
      explorer.go(
        grid && lead !== null && list
          ? beside(list, lead, down)
          : step(down ? 1 : -1),
        event.shiftKey,
      );
      break;
    }
    case "ArrowRight":
      if (grid) {
        explorer.go(step(1), event.shiftKey);
      } else if (at?.folder && !at.open) {
        explorer.toggle(at.path);
      } else if (at?.folder && folderOf(step(1) ?? "") === at.path) {
        explorer.go(step(1), false);
      }
      break;
    case "ArrowLeft":
      if (grid) {
        explorer.go(step(-1), event.shiftKey);
      } else if (at?.folder && at.open) {
        explorer.toggle(at.path);
      } else if (at && folderOf(at.path) !== "") {
        explorer.go(folderOf(at.path), false);
      }
      break;
    case "Home":
      explorer.go(order[0] ?? null, event.shiftKey);
      break;
    case "End":
      explorer.go(order.at(-1) ?? null, event.shiftKey);
      break;
    case "Enter":
      if (at) {
        explorer.pick(at.path);
        explorer.toggle(at.path);
      }
      break;
    case "Mod+a":
    case "Mod+A":
      explorer.selectAll();
      break;
    case "Mod+x":
    case "Mod+X":
      explorer.clip(true);
      break;
    case "Mod+c":
    case "Mod+C":
      explorer.clip(false);
      break;
    case "Mod+v":
    case "Mod+V":
      explorer.paste();
      break;
    case "Escape":
      if (explorer.uncut()) {
        break;
      }
      if (selection.paths.size === 0) {
        return;
      }
      explorer.clear();
      break;
    case "F2":
      if (lead !== null) {
        explorer.rename(lead);
      }
      break;
    // Keyboards without a Delete key, as on many Macs, delete with Command and Backspace, as Finder does.
    case "Delete":
    case "Mod+Backspace":
      if (event.shiftKey || (command && !event.metaKey)) {
        return;
      }
      explorer.remove();
      break;
    default:
      return;
  }
  event.preventDefault();
}
