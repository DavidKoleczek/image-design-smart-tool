import type { ReferenceEntry } from "@/api/types";
import { Icon } from "@/components/ui/icon";
import { togglePin } from "@/features/references/lib/library";
import { ReferenceThumb } from "@/features/references/ReferenceThumb";
import { dimensions } from "@/lib/format";
import { baseName, folderOf } from "@/lib/paths";
import { cn } from "@/lib/utils";

const INDENT = 16;

export type Shown = {
  entry: ReferenceEntry;
  /** What it is called where it shows: in a tree of folders, its name in its folder. */
  label: string;
  picked: boolean;
  pinned: boolean;
  /** Why it cannot be added now. */
  blocked: string | null;
  onToggle: () => void;
  onExpand: () => void;
};

export function PinButton({
  entry,
  pinned,
  className,
}: {
  entry: ReferenceEntry;
  pinned: boolean;
  className?: string;
}) {
  return (
    <button
      type="button"
      aria-pressed={pinned}
      aria-label={pinned ? `Unpin ${entry.name}` : `Pin ${entry.name}`}
      title={pinned ? "Unpin" : "Pin"}
      onClick={() => togglePin(entry.path)}
      className={cn(
        "absolute grid size-5.5 place-items-center rounded-sm group-focus-within:opacity-100 group-hover:opacity-100 hover:text-ink",
        pinned ? "text-accent-ink" : "text-ink-muted opacity-0",
        className,
      )}
    >
      <Icon name={pinned ? "pinned" : "pin"} />
    </button>
  );
}

export function ExpandButton({
  entry,
  onExpand,
  className,
}: {
  entry: ReferenceEntry;
  onExpand: () => void;
  className?: string;
}) {
  return (
    <button
      type="button"
      aria-label={`Expand ${entry.name}`}
      title="Expand"
      onClick={onExpand}
      className={cn(
        "absolute grid size-5.5 place-items-center rounded-sm text-ink-muted opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 hover:text-ink",
        className,
      )}
    >
      <Icon name="expand" />
    </button>
  );
}

export function Tile({
  entry,
  label,
  picked,
  pinned,
  blocked,
  onToggle,
  onExpand,
}: Shown) {
  return (
    // Skipped while scrolled out of view, so a folder of hundreds keeps up as the dialog is resized. The margin leaves
    // room for the ring of one that is picked.
    <li className="group relative min-w-0 [contain-intrinsic-size:auto_210px] [content-visibility:auto] [overflow-clip-margin:4px]">
      <button
        type="button"
        aria-pressed={picked}
        aria-disabled={blocked ? true : undefined}
        title={blocked ?? undefined}
        onClick={() => !blocked && onToggle()}
        className={cn(
          "relative block aspect-square w-full cursor-default overflow-hidden rounded-sm border focus-visible:focus-ring focus-visible:outline-none",
          picked
            ? "border-accent-ink ring-1 ring-accent-ink"
            : "border-line hover:border-ink-muted",
          blocked && "opacity-45",
        )}
      >
        <ReferenceThumb
          reference={entry}
          whole
          className="size-full rounded-none border-0"
        />
        {picked && (
          <span className="absolute right-1 bottom-1 grid size-4.5 place-items-center rounded-full bg-accent text-on-accent">
            <Icon name="check" />
          </span>
        )}
      </button>
      <ExpandButton
        entry={entry}
        onExpand={onExpand}
        className="top-1 right-7.5 bg-panel/90"
      />
      <PinButton
        entry={entry}
        pinned={pinned}
        className="top-1 right-1 bg-panel/90"
      />
      <p
        title={entry.name}
        className="mt-1 truncate mono-annotation text-ink-muted"
      >
        {label}
      </p>
    </li>
  );
}

export function Row({
  entry,
  label,
  picked,
  pinned,
  blocked,
  onToggle,
  onExpand,
  depth,
}: Shown & {
  /** How deep it sits in a tree of folders; omit in a flat list. */
  depth?: number;
}) {
  return (
    <li className="group relative">
      <button
        type="button"
        aria-pressed={picked}
        aria-disabled={blocked ? true : undefined}
        title={blocked ?? undefined}
        onClick={() => !blocked && onToggle()}
        style={
          depth === undefined ? undefined : { paddingLeft: 26 + depth * INDENT }
        }
        className={cn(
          "flex h-6.5 w-full cursor-default items-center gap-2 rounded-sm pr-14 pl-2 text-left whitespace-nowrap outline-none hover:bg-hover focus-visible:bg-hover",
          picked && "bg-accent-soft hover:bg-accent-soft",
          blocked && "opacity-45",
        )}
      >
        <ReferenceThumb reference={entry} className="size-4.5" />
        <span
          title={entry.name}
          className={cn("min-w-0 flex-1 truncate", picked && "font-medium")}
        >
          {label}
        </span>
        <span className="w-24 shrink-0 mono-annotation text-ink-muted">
          {entry.width !== null &&
            entry.height !== null &&
            dimensions(entry.width, entry.height)}
        </span>
        <span className="grid w-4 shrink-0 place-items-center text-accent-ink">
          {picked && <Icon name="check" />}
        </span>
      </button>
      <ExpandButton
        entry={entry}
        onExpand={onExpand}
        className="top-0.5 right-7.5"
      />
      <PinButton entry={entry} pinned={pinned} className="top-0.5 right-1" />
    </li>
  );
}

/** A folder's line in the tree, which opens and closes it, as in the list of your images. */
export function FolderRow({
  path,
  depth,
  open,
  onToggle,
}: {
  path: string;
  depth: number;
  open: boolean;
  onToggle: () => void;
}) {
  return (
    <li>
      <button
        type="button"
        aria-expanded={open}
        onClick={onToggle}
        style={{ paddingLeft: 8 + depth * INDENT }}
        className="flex h-6.5 w-full cursor-default items-center gap-1 rounded-sm pr-2 text-left whitespace-nowrap outline-none hover:bg-hover focus-visible:bg-hover"
      >
        <Icon
          name="chevron"
          className={cn(
            "text-ink-muted transition-transform",
            !open && "-rotate-90",
          )}
        />
        <Icon name="folder" className="mr-0.5 text-ink-muted" />
        <span title={path} className="min-w-0 truncate">
          {baseName(path)}
        </span>
      </button>
    </li>
  );
}

/** What heads a folder's images in the grid, and opens and closes it, as in the grid of your images. */
export function FolderHeading({
  path,
  open,
  onToggle,
}: {
  path: string;
  open: boolean;
  onToggle: () => void;
}) {
  const above = folderOf(path);
  return (
    <h3>
      <button
        type="button"
        aria-expanded={open}
        onClick={onToggle}
        className="flex h-6 w-full cursor-default items-center gap-1.5 rounded-sm mono-annotation whitespace-nowrap text-ink-muted outline-none hover:bg-hover focus-visible:bg-hover"
      >
        <Icon
          name="chevron"
          className={cn("transition-transform", !open && "-rotate-90")}
        />
        <Icon name="folder" />
        <span title={path} className="flex min-w-0 truncate">
          {above && <span className="truncate">{above}/</span>}
          <span className="shrink-0">{baseName(path)}</span>
        </span>
      </button>
    </h3>
  );
}
