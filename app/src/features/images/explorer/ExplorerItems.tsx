import { createPortal } from "react-dom";

import { Icon } from "@/components/ui/icon";
import {
  INDENT,
  type Drawing,
  type Pending,
} from "@/features/images/explorer/explorerNav";
import { NameField } from "@/features/images/explorer/NameField";
import type { Dragging } from "@/features/images/explorer/useDrag";
import type { Explorer as Model } from "@/features/images/explorer/useExplorer";
import type { Row } from "@/features/images/lib/tree";
import { baseName, folderOf, splitName } from "@/lib/paths";
import { cn } from "@/lib/utils";

type ItemContext = {
  row: Row;
  explorer: Model;
  current: string | null;
  stop: string | null;
  dragging: Dragging | null;
  draw: Drawing;
  onFocusPath: (path: string) => void;
};

function itemState(
  row: Row,
  explorer: Model,
  current: string | null,
  stop: string | null,
  dragging: Dragging | null,
) {
  const selected = explorer.selection.paths.has(row.path);
  return {
    props: {
      role: "treeitem" as const,
      "aria-selected": selected,
      "aria-current": row.path === current || undefined,
      "data-path": row.path,
      tabIndex: row.path === stop ? 0 : -1,
    },
    selected,
    naming: explorer.editing?.path === row.path,
    // What was cut shows faded until it is pasted.
    cut: explorer.isCut(row.path) && "opacity-50",
    // The folder a drop would land in is outlined.
    target:
      row.folder &&
      dragging?.into === row.path &&
      "ring-1 ring-accent ring-inset",
  };
}

function NameSlot({
  row,
  explorer,
  onFocusPath,
}: {
  row: Row;
  explorer: Model;
  onFocusPath: (path: string) => void;
}) {
  const name = baseName(row.path);
  const { editing } = explorer;
  if (editing?.path !== row.path) {
    return (
      <span data-name title={row.path} className="min-w-0 truncate">
        {name}
      </span>
    );
  }
  const [stem, extension] = row.folder ? [name, ""] : splitName(name);
  return (
    <NameField
      name={stem}
      extension={extension}
      onKeep={(typed, byKey) => {
        const kept = explorer.keep(typed);
        if (byKey && kept !== null) {
          onFocusPath(kept);
        }
      }}
      onDrop={(byKey) => {
        explorer.drop();
        if (byKey && editing.kind === "rename") {
          onFocusPath(row.path);
        }
      }}
    />
  );
}

/** A single row in the details tree view (folder or file). */
export function ExplorerLine({
  row,
  explorer,
  current,
  stop,
  dragging,
  draw,
  onFocusPath,
}: ItemContext) {
  const { props, selected, naming, cut, target } = itemState(
    row,
    explorer,
    current,
    stop,
    dragging,
  );
  const viewed = row.path === current;
  return (
    <div
      {...props}
      aria-level={row.depth + 1}
      aria-expanded={row.folder ? row.open : undefined}
      style={{ paddingLeft: (row.folder ? 8 : 26) + row.depth * INDENT }}
      className={cn(
        "relative flex h-6.5 scroll-mt-7 items-center gap-2 rounded-sm pr-2 whitespace-nowrap outline-none focus-visible:focus-ring",
        selected ? "bg-accent-soft" : "hover:bg-hover",
        cut,
        target,
      )}
    >
      {viewed && (
        <span className="absolute inset-y-1 left-0 w-0.5 rounded-sm bg-accent" />
      )}
      <span
        data-handle
        className={cn(
          "flex min-w-12 items-center",
          row.folder ? "gap-1" : "gap-2",
          naming && "flex-1",
          viewed && "font-medium",
        )}
      >
        {row.folder ? (
          <>
            <span data-toggle aria-hidden className="-m-1 p-1">
              <Icon
                name="chevron"
                className={cn(
                  "text-ink-muted transition-transform",
                  !row.open && "-rotate-90",
                )}
              />
            </span>
            <Icon name="folder" className="mr-0.5 text-ink-muted" />
          </>
        ) : (
          draw.icon(row.path)
        )}
        <NameSlot row={row} explorer={explorer} onFocusPath={onFocusPath} />
      </span>
      {!naming && (
        <>
          <span className="min-w-0 flex-1" />
          {!row.folder && draw.detail(row.path)}
        </>
      )}
    </div>
  );
}

/** A folder section heading in the grid view. */
export function ExplorerHeading({
  row,
  explorer,
  current,
  stop,
  dragging,
  onFocusPath,
}: Omit<ItemContext, "draw">) {
  const { props, selected, naming, cut, target } = itemState(
    row,
    explorer,
    current,
    stop,
    dragging,
  );
  const above = folderOf(row.path);
  return (
    <div
      {...props}
      aria-level={1}
      aria-expanded={row.open}
      className={cn(
        "mt-1 flex h-7 scroll-mt-1 items-center rounded-sm px-2 mono-annotation whitespace-nowrap text-ink-muted outline-none focus-visible:focus-ring",
        selected ? "bg-accent-soft text-ink" : "hover:bg-hover",
        cut,
        target,
      )}
    >
      <span
        data-handle
        className={cn("flex min-w-12 items-center gap-1.5", naming && "flex-1")}
      >
        <span data-toggle aria-hidden className="-m-1 p-1">
          <Icon
            name="chevron"
            className={cn("transition-transform", !row.open && "-rotate-90")}
          />
        </span>
        <Icon name="folder" />
        {above && <span className="-mr-1.5 truncate">{above}/</span>}
        <NameSlot row={row} explorer={explorer} onFocusPath={onFocusPath} />
      </span>
    </div>
  );
}

/** A single file preview tile in the grid view. */
export function ExplorerTile({
  row,
  explorer,
  current,
  stop,
  dragging,
  draw,
  onFocusPath,
}: ItemContext) {
  const { props, selected, naming, cut } = itemState(
    row,
    explorer,
    current,
    stop,
    dragging,
  );
  return (
    <div
      {...props}
      aria-level={2}
      data-handle
      className={cn(
        "flex min-w-0 scroll-mt-1 flex-col gap-1 rounded-md p-1 outline-none focus-visible:focus-ring",
        selected ? "bg-accent-soft" : "hover:bg-hover",
        row.path === current && "ring-1 ring-accent ring-inset",
        cut,
      )}
    >
      {draw.tile(row.path)}
      <span className="flex min-w-0 items-center gap-1 text-caption font-medium">
        {!naming && draw.mark(row.path)}
        <NameSlot row={row} explorer={explorer} onFocusPath={onFocusPath} />
      </span>
    </div>
  );
}

/** Placeholder line in details view for a new image being described. */
export function PendingLine({
  pending,
  depth,
}: {
  pending: Pending;
  depth: number;
}) {
  return (
    <div
      role="none"
      style={{ paddingLeft: 26 + depth * INDENT }}
      className="flex h-6.5 items-center gap-2 rounded-sm bg-accent-soft pr-2 whitespace-nowrap"
    >
      {pending.icon}
      <span className="min-w-10 flex-1 truncate font-medium">
        {pending.label}
      </span>
    </div>
  );
}

/** Placeholder tile in grid view for a new image being described. */
export function PendingTile({ pending }: { pending: Pending }) {
  return (
    <div
      role="none"
      className="flex min-w-0 flex-col gap-1 rounded-md bg-accent-soft p-1"
    >
      {pending.tile}
      <span className="truncate text-caption font-medium">{pending.label}</span>
    </div>
  );
}

/** Floating drag preview portal rendered over the viewport while entries are dragged. */
export function DragGhost({
  dragging,
  explorer,
  draw,
  ghostRef,
}: {
  dragging: Dragging | null;
  explorer: Model;
  draw: Drawing;
  ghostRef: (element: HTMLElement | null) => void;
}) {
  const carried = dragging?.paths ?? [];
  if (carried.length === 0) {
    return null;
  }
  const one = carried.length === 1 ? explorer.row(carried[0]) : undefined;
  // Over everything, where nothing the tree is in can clip it.
  return createPortal(
    <div
      ref={ghostRef}
      aria-hidden
      className="pointer-events-none fixed top-0 left-0 z-50 flex h-7 max-w-56 items-center gap-2 rounded-sm border border-line bg-raised px-2 text-body whitespace-nowrap text-ink shadow-popover"
    >
      {dragging?.copy && <Icon name="add" className="size-3 text-accent-ink" />}
      {one ? (
        <>
          {one.folder ? (
            <Icon name="folder" className="text-ink-muted" />
          ) : (
            draw.icon(one.path)
          )}
          <span className="min-w-0 truncate">{baseName(one.path)}</span>
        </>
      ) : (
        `${carried.length} items`
      )}
    </div>,
    document.body,
  );
}
