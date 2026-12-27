import { useRef, type PointerEvent } from "react";

import type { AppFolder } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Icon, type IconName } from "@/components/ui/icon";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@/components/ui/menu";
import { Tooltip } from "@/components/ui/tooltip";
import { FOLDER, type Source } from "@/features/references/useReferenceLibrary";
import { osBaseName } from "@/lib/paths";
import { useReorder } from "@/lib/reorder";
import { cn } from "@/lib/utils";

function RailItem({
  icon,
  label,
  title,
  active = false,
  dragging = false,
  onClick,
  onRemove,
  onDragStart,
}: {
  icon: IconName;
  label: string;
  title?: string;
  active?: boolean;
  /** Whether it is being dragged to another place in its list. */
  dragging?: boolean;
  onClick: () => void;
  onRemove?: () => void;
  onDragStart?: (event: PointerEvent) => void;
}) {
  return (
    <li className="group relative" onPointerDown={onDragStart}>
      <button
        type="button"
        title={title}
        aria-current={active || undefined}
        onClick={onClick}
        className={cn(
          "flex h-7 w-full cursor-default items-center gap-2 rounded-sm pr-1.5 pl-2 text-left text-label outline-none select-none hover:bg-hover focus-visible:bg-hover",
          active && "bg-accent-soft hover:bg-accent-soft",
          dragging && "bg-hover",
        )}
      >
        <Icon name={icon} className="text-ink-muted" />
        <span className="min-w-0 flex-1 truncate">{label}</span>
      </button>
      {onRemove && (
        <button
          type="button"
          aria-label={`Unpin ${label}`}
          title="Unpin"
          onClick={onRemove}
          className="absolute top-1 right-1 hidden size-5 place-items-center rounded-sm text-ink-muted group-focus-within:grid group-hover:grid hover:bg-hover hover:text-ink"
        >
          <Icon name="close" />
        </button>
      )}
    </li>
  );
}

/** The left source navigation rail of the reference library, including pinned folders and file picking. */
export function ReferenceRail({
  shows,
  folders,
  onShow,
  onChoose,
  onPinFolder,
  onUnpinFolder,
  onMoveFolder,
}: {
  shows: Source;
  folders: AppFolder[];
  onShow: (source: Source) => void;
  onChoose: (folder: string | null) => void;
  onPinFolder: (kind: AppFolder["shows"]) => void;
  onUnpinFolder: (path: string) => void;
  onMoveFolder: (path: string, index: number) => void;
}) {
  const pinnedFolders = useRef<HTMLUListElement>(null);
  const reorder = useReorder(pinnedFolders, false, onMoveFolder);

  return (
    <nav
      aria-label="Library"
      className="flex w-44 shrink-0 flex-col overflow-y-auto border-r border-line p-1"
    >
      <ul className="flex flex-col gap-px">
        <RailItem
          icon="pinned"
          label="Pinned"
          active={shows === "pinned"}
          onClick={() => onShow("pinned")}
        />
        <RailItem
          icon="image"
          label="Images here"
          active={shows === "here"}
          onClick={() => onShow("here")}
        />
        <RailItem
          icon="clock"
          label="Used before"
          active={shows === "used"}
          onClick={() => onShow("used")}
        />
        <RailItem
          icon="copy"
          label="Earlier versions"
          active={shows === "versions"}
          onClick={() => onShow("versions")}
        />
      </ul>
      <div className="mt-2 flex items-center justify-between pl-2 text-caption font-medium text-ink-muted">
        Folders
        <Menu>
          <Tooltip content="Pin a folder">
            <MenuTrigger
              render={<Button size="sm" icon aria-label="Pin a folder" />}
            >
              <Icon name="add" />
            </MenuTrigger>
          </Tooltip>
          <MenuContent>
            <MenuItem onClick={() => onPinFolder("files")}>
              <Icon name="folder" />
              Folder to browse here...
            </MenuItem>
            <MenuItem onClick={() => onPinFolder("dialog")}>
              <Icon name="file" />
              Folder to choose files from...
            </MenuItem>
          </MenuContent>
        </Menu>
      </div>
      <ul ref={pinnedFolders} className="flex flex-col gap-px">
        {folders.map((folder) => (
          <RailItem
            key={folder.path}
            icon="folder"
            label={osBaseName(folder.path)}
            title={
              folder.shows === "dialog"
                ? `Choose files from ${folder.path}`
                : folder.path
            }
            active={shows === `${FOLDER}${folder.path}`}
            dragging={reorder.dragging === folder.path}
            onClick={() => {
              if (reorder.dragged()) {
                return;
              }
              if (folder.shows === "dialog") {
                onChoose(folder.path);
              } else {
                onShow(`${FOLDER}${folder.path}`);
              }
            }}
            onRemove={() => !reorder.dragged() && onUnpinFolder(folder.path)}
            onDragStart={(event) => reorder.start(folder.path, event)}
          />
        ))}
      </ul>
      <ul className="mt-auto border-t border-line pt-1">
        <RailItem
          icon="file"
          label="Choose files..."
          onClick={() => onChoose(null)}
        />
      </ul>
    </nav>
  );
}
