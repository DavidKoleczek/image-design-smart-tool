import {
  useEffect,
  useRef,
  useState,
  type MouseEvent,
  type ReactNode,
} from "react";

import {
  ContextMenu,
  ContextMenuContent,
  ContextMenuTrigger,
} from "@/components/ui/menu";
import {
  DragGhost,
  ExplorerHeading,
  ExplorerLine,
  ExplorerTile,
  PendingLine,
  PendingTile,
} from "@/features/images/explorer/ExplorerItems";
import {
  entryOf,
  handleExplorerKey,
  inTree,
  itemOf,
  pendingAt,
  type Drawing,
  type Pending,
} from "@/features/images/explorer/explorerNav";
import { useBox } from "@/features/images/explorer/useBox";
import { useDrag } from "@/features/images/explorer/useDrag";
import type { Explorer as Model } from "@/features/images/explorer/useExplorer";
import { readDrop } from "@/features/images/lib/drops";
import { boxed, only } from "@/features/images/lib/selection";
import type { Entry } from "@/features/images/lib/tree";
import { cn } from "@/lib/utils";

export type { Drawing };

/**
 * A file tree, as details, one line an entry, or as a grid of the files under the folder each is in, with folders that
 * open and close in both. Clicks, Ctrl and Shift, the arrow keys, and a box drawn from blank space select as in a file
 * manager. A name is typed in place, entries are dragged to another folder or cut, copied, and pasted there, and
 * files are dropped in from outside. `useExplorer` holds what it shows.
 */
export function Explorer({
  explorer,
  label,
  current,
  draw,
  header,
  pending,
  children,
}: {
  explorer: Model;
  /** Names the tree, for a screen reader. */
  label: string;
  /** The file in view, which is marked whether or not it is selected. */
  current: string | null;
  draw: Drawing;
  /** Stays at the top of the details view, over the lines, such as the names of what `detail` shows. */
  header?: ReactNode;
  /**
   * A file that is not there yet, such as a new one being described. It shows last in its folder, "" for the top,
   * while that folder shows: `icon` and `label` as a file's are in a line, and `tile` and `label` in the grid.
   */
  pending?: Pending;
  /** Shows under the entries. */
  children?: ReactNode;
}) {
  const list = useRef<HTMLDivElement>(null);
  const { selection, order, view } = explorer;
  const { box, start, drew } = useBox(list, (adding) => {
    const kept = adding ? selection : null;
    return (touched) => explorer.select(boxed(kept, touched));
  });
  const drag = useDrag(list, {
    take: explorer.take,
    folderAt: explorer.folderAt,
    allows: explorer.allows,
    onHold: explorer.hold,
    onDrop: explorer.putInto,
    onFiles: (transfer, folder) =>
      void readDrop(transfer).then((dropped) =>
        explorer.bring(dropped, folder),
      ),
  });
  const { dragging } = drag;
  // What the menu is about: the entry that was right clicked, or none for the space under the entries.
  const [menuOn, setMenuOn] = useState<Entry | null>(null);
  // The one stop the Tab key makes in the tree: where the keys last were, or the top.
  const stop = selection.lead ?? order[0] ?? null;
  const lead = selection.lead;

  // The keys move the focus with the selection, while the focus is in the tree and not in a name being typed.
  useEffect(() => {
    const element = list.current;
    const focused = document.activeElement;
    if (
      lead !== null &&
      element?.contains(focused) &&
      !(focused instanceof HTMLInputElement)
    ) {
      itemOf(element, lead)?.focus();
    }
  }, [lead]);

  const focusOn = (path: string) =>
    requestAnimationFrame(() => {
      if (list.current) {
        itemOf(list.current, path)?.focus();
      }
    });

  const clicked = (event: MouseEvent) => {
    if (!inTree(event) || drew() || drag.dragged()) {
      return;
    }
    const path = entryOf(event);
    if (path === null) {
      explorer.clear();
      list.current?.focus();
    } else if ((event.target as HTMLElement).closest("[data-toggle]")) {
      explorer.toggle(path);
    } else {
      explorer.click(path, {
        toggle: event.ctrlKey || event.metaKey,
        range: event.shiftKey,
      });
    }
  };

  // A double click on a name renames it, as in a file manager. Anywhere else on a file it opens it to stay.
  const doubleClicked = (event: MouseEvent) => {
    const path = entryOf(event);
    if (path === null || !inTree(event)) {
      return;
    }
    if ((event.target as HTMLElement).closest("[data-name]")) {
      explorer.rename(path);
    } else {
      explorer.openTab(path);
    }
  };

  // The middle button opens a file in a tab of its own, as a link opens in a browser, rather than scrolling.
  const middleClicked = (event: MouseEvent) => {
    const path = entryOf(event);
    if (event.button === 1 && path !== null && inTree(event)) {
      explorer.openTab(path);
    }
  };

  const menuOpened = (event: MouseEvent) => {
    // A name being typed keeps the menu a field has, to paste into it.
    if ((event.target as HTMLElement).closest("input") !== null) {
      event.stopPropagation();
      return;
    }
    const row = explorer.row(entryOf(event) ?? "");
    setMenuOn(row ? { path: row.path, folder: row.folder } : null);
    // A right click on an entry outside the selection selects it first, so the menu is about what looks picked.
    if (row && !selection.paths.has(row.path)) {
      explorer.select(only(row.path));
    }
  };

  const waiting = pending && pendingAt(explorer.rows, pending.folder);
  const itemProps = {
    explorer,
    current,
    stop,
    dragging,
    draw,
    onFocusPath: focusOn,
  };

  return (
    <ContextMenu>
      <ContextMenuTrigger
        ref={list}
        role="tree"
        aria-label={label}
        aria-multiselectable
        tabIndex={-1}
        onClick={clicked}
        onDoubleClick={doubleClicked}
        onMouseDown={(event) => event.button === 1 && event.preventDefault()}
        onAuxClick={middleClicked}
        onContextMenuCapture={menuOpened}
        onKeyDown={(event) => handleExplorerKey(event, explorer, list.current)}
        onPointerDown={(event) => {
          start(event);
          drag.start(event);
        }}
        onDragOver={(event) => drag.files.onDragOver(event)}
        onDragLeave={(event) => drag.files.onDragLeave(event)}
        onDrop={(event) => drag.files.onDrop(event)}
        className={cn(
          "relative min-h-0 flex-1 overflow-y-auto px-1.5 pb-2 outline-none select-none",
          dragging?.into === "" && "ring-1 ring-accent ring-inset",
        )}
      >
        {view === "details" && header}
        {view === "details" ? (
          <>
            {explorer.rows.slice(0, waiting?.at).map((row) => (
              <ExplorerLine key={row.path} row={row} {...itemProps} />
            ))}
            {pending && waiting && (
              <PendingLine
                key=":pending"
                pending={pending}
                depth={waiting.depth}
              />
            )}
            {waiting &&
              explorer.rows
                .slice(waiting.at)
                .map((row) => (
                  <ExplorerLine key={row.path} row={row} {...itemProps} />
                ))}
          </>
        ) : (
          explorer.sections.map((folder) => {
            const row = explorer.row(folder.path);
            const open = row?.open ?? true;
            const here = pending?.folder === folder.path;
            return (
              <div key={folder.path} role="none" data-folder={folder.path}>
                {row && (
                  <ExplorerHeading
                    row={row}
                    explorer={explorer}
                    current={current}
                    stop={stop}
                    dragging={dragging}
                    onFocusPath={focusOn}
                  />
                )}
                {open && (folder.files.length > 0 || here) && (
                  <div
                    role="none"
                    className="grid grid-cols-[repeat(auto-fill,minmax(96px,1fr))] gap-1.5 p-0.5"
                  >
                    {folder.files.map((path) => {
                      const file = explorer.row(path);
                      return file ? (
                        <ExplorerTile
                          key={file.path}
                          row={file}
                          {...itemProps}
                        />
                      ) : null;
                    })}
                    {here && pending && <PendingTile pending={pending} />}
                  </div>
                )}
              </div>
            );
          })
        )}
        {children}
        {box && (
          <div
            aria-hidden
            style={box}
            className="pointer-events-none absolute z-10 rounded-[2px] border border-accent bg-accent/15"
          />
        )}
      </ContextMenuTrigger>
      <ContextMenuContent>{draw.menu(menuOn)}</ContextMenuContent>
      <DragGhost
        dragging={dragging}
        explorer={explorer}
        draw={draw}
        ghostRef={(element) => drag.ghost(element)}
      />
    </ContextMenu>
  );
}
