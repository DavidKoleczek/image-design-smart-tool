import { useEffect, useState, type RefObject } from "react";

import { relinkImage } from "@/api/images";
import type { ImageListing } from "@/api/types";
import { updateSettings, useSettings } from "@/app/settings";
import { appStateNow, updateAppState, useAppState } from "@/app/state";
import { Thumb } from "@/components/Thumb";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Kbd } from "@/components/ui/kbd";
import { LoadingMark } from "@/components/ui/loading-mark";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@/components/ui/menu";
import { Notice } from "@/components/ui/notice";
import { Tooltip } from "@/components/ui/tooltip";
import { Explorer, type Drawing } from "@/features/images/explorer/Explorer";
import { FolderButtons } from "@/features/images/explorer/FolderButtons";
import { useExplorer } from "@/features/images/explorer/useExplorer";
import type { ImageActions } from "@/features/images/ImageMenu";
import {
  Arriving,
  Details,
  ImagesHeader,
  Trouble,
} from "@/features/images/ImageRowParts";
import { ImagesContextMenu } from "@/features/images/ImagesContextMenu";
import {
  changedAt,
  shortDirectory,
  useArriving,
} from "@/features/images/lib/images";
import {
  bringIn,
  bringInChosen,
  copy,
  dismissFailures,
  makeFolder,
  move,
  refused,
  reportFailure,
  useFailures,
  type Chosen,
} from "@/features/images/lib/organize";
import { filePicture } from "@/features/images/lib/pictures";
import { matching, type Entry } from "@/features/images/lib/tree";
import { describe } from "@/lib/errors";
import { baseName, topmost, within } from "@/lib/paths";
import { onRenamed } from "@/lib/renames";

const NONE: ReadonlySet<string> = new Set();

/**
 * The pane on the left: the images and folders of the app's workspace as a file manager shows them, over the
 * directory they are kept in.
 */
export function ImagesPane({
  listing,
  current,
  creating,
  search,
  hereRef,
  onNew,
  newFolder,
  onSelect,
  onOpenTab,
  onRemove,
  onChanged,
  ...references
}: Omit<ImageActions, "onDelete"> & {
  listing: ImageListing | null;
  /** The name of the image in view; none while a new image is being described. */
  current: string | null;
  /** The folder of the new image being described, which shows last in that folder; null while none is. */
  creating: string | null;
  /** The search field, so a key can put focus in it. */
  search: RefObject<HTMLInputElement | null>;
  /** Kept up to date with the folder the selection is in, where a new image goes; null while none is selected. */
  hereRef: RefObject<string | null>;
  /** Start a new image in the folder, or by default where a new image goes. */
  onNew: (folder?: string) => void;
  /** Where a new image goes by default, which is where Add brings images in. */
  newFolder: () => string;
  onSelect: (name: string) => void;
  /** Delete was asked for, of these images and folders, none of them inside another. */
  onRemove: (entries: Entry[]) => void;
  /** The server was asked for something that changes what it lists. */
  onChanged: () => Promise<void>;
}) {
  const [query, setQuery] = useState("");
  const { settings } = useSettings();
  const { state } = useAppState();
  const failures = useFailures();
  const arriving = useArriving();
  const grid = settings.images_view === "grid";
  const latest = settings.images_sort === "latest";
  const searching = query.trim() !== "";
  const images = new Map(
    (listing?.images ?? []).map((image) => [image.name, image]),
  );
  const folders = listing?.folders ?? [];
  const entries: Entry[] = [
    ...folders.map((path) => ({ path, folder: true })),
    ...[...images.keys()].map((path) => ({ path, folder: false })),
  ];
  const found = matching(entries, query);
  // An image a request is working on, or one still on its way in, stays where it is until that ends.
  const fixed = new Set([
    ...[...images.values()]
      .filter((image) => image.status === "running")
      .map((image) => image.name),
    ...arriving.keys(),
  ]);

  const explorer = useExplorer({
    entries: found,
    every: entries,
    view: grid ? "grid" : "details",
    changed: latest
      ? (path) => {
          const image = images.get(path);
          // One still on its way in is the latest there is.
          return image && !arriving.has(path) ? changedAt(image) : Infinity;
        }
      : undefined,
    current,
    // A search opens every folder, since what it found may be in a closed one.
    closed: searching ? NONE : new Set(state.closed_folders),
    fixed,
    keeps: creating,
    onOpen: onSelect,
    onOpenTab,
    onToggle: (folder, open) =>
      updateAppState((before) => ({
        ...before,
        closed_folders: before.closed_folders
          .filter((each) => each !== folder)
          .concat(open ? [] : [folder]),
      })),
    onMove: move,
    onCopy: (from, to, folder) =>
      copy(from, to, folder, folders, [...images.keys()]),
    onNewFolder: makeFolder,
    onDelete: (picked) => {
      const tops = new Set(topmost(picked.map((entry) => entry.path)));
      onRemove(picked.filter((entry) => tops.has(entry.path)));
    },
    onFiles: (dropped, folder) => {
      const taken = new Set(entries.map((entry) => entry.path.toLowerCase()));
      bringIn(dropped, folder, (path) => taken.has(path.toLowerCase()));
    },
  });
  const { follow } = explorer;
  useEffect(() => onRenamed(follow), [follow]);
  useEffect(() => {
    hereRef.current = explorer.here;
  }, [hereRef, explorer.here]);
  useEffect(
    () => () => {
      hereRef.current = null;
    },
    [hereRef],
  );
  // A new image shows in the folder it goes in, which opens to show it, as do the folders that folder is in.
  useEffect(() => {
    if (
      creating &&
      appStateNow().closed_folders.some((folder) => within(creating, folder))
    ) {
      updateAppState((before) => ({
        ...before,
        closed_folders: before.closed_folders.filter(
          (folder) => !within(creating, folder),
        ),
      }));
    }
  }, [creating]);

  /** Ask for image files, or a folder of them, in the machine's own dialog, and bring them into the folder. */
  const add = (chosen: Chosen, folder: string) =>
    void bringInChosen(chosen, folder)
      .then((left) => {
        for (const { what, why } of left) {
          reportFailure(what, why);
        }
      })
      .then(onChanged);

  /** Ask the server for something about an image by its name, and say so when it could not be done. */
  const ask = (asked: Promise<unknown>, otherwise: string) =>
    void asked
      .catch((cause: unknown) => reportFailure(otherwise, describe(cause)))
      .then(onChanged);

  const draw: Drawing = {
    icon: (path) => {
      const upload = arriving.get(path);
      if (upload !== undefined) {
        return <Arriving upload={upload} className="size-4.5 rounded-[2px]" />;
      }
      const image = images.get(path);
      return (
        image && (
          <Thumb
            picture={filePicture(image, true)}
            className="size-4.5 rounded-[2px]"
          />
        )
      );
    },
    detail: (path) => {
      if (arriving.has(path)) {
        return <LoadingMark />;
      }
      const image = images.get(path);
      return image && <Details image={image} />;
    },
    tile: (path) => {
      const upload = arriving.get(path);
      if (upload !== undefined) {
        return <Arriving upload={upload} className="aspect-square w-full" />;
      }
      const image = images.get(path);
      return (
        image && (
          <Thumb
            picture={filePicture(image, true)}
            shape={image}
            animated={(image.frames ?? 1) > 1}
            className="aspect-square w-full"
          />
        )
      );
    },
    mark: (path) => {
      const image = images.get(path);
      return (
        <>
          {(arriving.has(path) || image?.status === "running") && (
            <LoadingMark />
          )}
          {image && <Trouble image={image} />}
        </>
      );
    },
    menu: (entry) => (
      <ImagesContextMenu
        entry={entry}
        explorer={explorer}
        images={images}
        directory={listing?.directory}
        onNew={onNew}
        onOpenTab={onOpenTab}
        onAdd={add}
        onAsk={ask}
        {...references}
      />
    ),
  };
  const toggle = grid ? "Show as details" : "Show as a grid";

  return (
    <nav
      aria-label="Your images"
      className="@container flex h-full min-w-0 flex-col bg-panel"
    >
      <header className="flex h-10 shrink-0 items-center gap-0.5 border-b border-line pr-2 pl-3">
        <h2 className="flex-1 truncate text-label">Your images</h2>
        <Tooltip content="New folder">
          <Button
            size="sm"
            icon
            aria-label="New folder"
            onClick={() => explorer.newFolder()}
          >
            <Icon name="folder-add" />
          </Button>
        </Tooltip>
        <Tooltip content={latest ? "Sort by name" : "Sort by latest"}>
          <Button
            size="sm"
            icon
            aria-label="Sort by latest"
            aria-pressed={latest}
            onClick={() =>
              updateSettings((before) => ({
                ...before,
                images_sort: latest ? "name" : "latest",
              }))
            }
          >
            <Icon name="sort" />
          </Button>
        </Tooltip>
        <Tooltip content={toggle}>
          <Button
            size="sm"
            icon
            aria-label={toggle}
            onClick={() =>
              updateSettings((before) => ({
                ...before,
                images_view: grid ? "details" : "grid",
              }))
            }
          >
            <Icon name={grid ? "list" : "grid"} />
          </Button>
        </Tooltip>
        <FolderButtons
          shown={explorer.rows
            .filter((row) => row.folder)
            .map((row) => row.open)}
          searching={searching}
          onToggleAll={(open) =>
            updateAppState((before) => ({
              ...before,
              closed_folders: open ? [] : explorer.folders,
            }))
          }
        />
      </header>
      <div className="m-2 flex shrink-0 items-center gap-1.5">
        <Tooltip content="New image" keys="N">
          <Button
            variant="secondary"
            aria-label="New image"
            onClick={() => onNew()}
          >
            <Icon name="add" />
            {/* The pane can be dragged narrower than the label and the search field need. */}
            <span className="hidden @3xs:inline">New image</span>
          </Button>
        </Tooltip>
        <Menu>
          <Tooltip content="Add">
            <MenuTrigger
              render={<Button variant="secondary" icon aria-label="Add" />}
            >
              <Icon name="import" />
            </MenuTrigger>
          </Tooltip>
          <MenuContent>
            <MenuItem onClick={() => add("images", newFolder())}>
              <Icon name="image" />
              Images
            </MenuItem>
            <MenuItem onClick={() => add("folder", newFolder())}>
              <Icon name="folder" />
              Folder
            </MenuItem>
          </MenuContent>
        </Menu>
        <label className="flex h-7 min-w-0 flex-1 items-center gap-2 rounded-sm border border-line-control bg-field pr-1.5 pl-2 transition-[background-color,border-color] focus-within:border-ink focus-within:bg-panel">
          <Icon name="search" className="text-ink-muted" />
          <input
            ref={search}
            value={query}
            placeholder="Search"
            aria-label="Search images"
            spellCheck={false}
            onChange={(event) => setQuery(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                setQuery("");
                event.currentTarget.blur();
              }
            }}
            className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-ink-muted"
          />
          <Kbd>/</Kbd>
        </label>
      </div>
      <Explorer
        explorer={explorer}
        label="Your images"
        current={current}
        draw={draw}
        header={<ImagesHeader />}
        pending={
          creating === null
            ? undefined
            : {
                folder: creating,
                label: "New image",
                icon: (
                  <span className="grid size-4.5 shrink-0 place-items-center rounded-[2px] border border-dashed border-line-control text-ink-muted">
                    <Icon name="add" className="size-3" />
                  </span>
                ),
                tile: (
                  <span className="grid aspect-square w-full place-items-center rounded-sm border border-dashed border-line-control text-ink-muted">
                    <Icon name="add" size={20} />
                  </span>
                ),
              }
        }
      >
        {found.length === 0 && searching && (
          <p className="px-3 py-2 text-ink-muted">
            No images match {query.trim()}.
          </p>
        )}
      </Explorer>
      {failures.length > 0 && (
        <Notice
          onDismiss={dismissFailures}
          className="m-2 max-h-32 overflow-y-auto"
        >
          {failures.map((failure, index) => (
            <p key={index}>
              <b className="font-medium text-danger">
                {"change" in failure ? refused(failure.change) : failure.what}
              </b>{" "}
              {failure.why}
            </p>
          ))}
        </Notice>
      )}
      {listing?.likely.map(({ name, new_name: likely }) => (
        <Notice key={name} tone="neutral" icon="warning" className="m-2">
          <p>
            <b className="font-medium">{name} is gone.</b> {likely} may be it.
          </p>
          <Button
            size="sm"
            variant="secondary"
            className="mt-1.5"
            onClick={() =>
              ask(relinkImage(name), `${baseName(name)} was not relinked.`)
            }
          >
            Relink
          </Button>
        </Notice>
      ))}
      {listing && listing.unreadable.length > 0 && (
        <Notice
          title="Some images could not be read."
          className="m-2 max-h-32 overflow-y-auto"
        >
          {listing.unreadable.join(" ")}
        </Notice>
      )}
      {listing && (
        <footer
          title={listing.directory}
          className="shrink-0 truncate border-t border-line px-3 py-2 mono-annotation text-ink-muted"
        >
          {shortDirectory(listing.directory)}
        </footer>
      )}
    </nav>
  );
}
