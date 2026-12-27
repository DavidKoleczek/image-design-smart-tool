import { useState } from "react";

import type { ImageListing, ReferenceEntry } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Icon } from "@/components/ui/icon";
import { LoadingMark } from "@/components/ui/loading-mark";
import { Notice } from "@/components/ui/notice";
import { Tooltip } from "@/components/ui/tooltip";
import { FolderButtons } from "@/features/images/explorer/FolderButtons";
import type { Reference } from "@/features/references/lib/store";
import {
  FolderHeading,
  FolderRow,
  Row,
  Tile,
  type Shown,
} from "@/features/references/ReferenceItems";
import { ReferencePreview } from "@/features/references/ReferencePreview";
import { ReferenceRail } from "@/features/references/ReferenceRail";
import { useReferenceLibrary } from "@/features/references/useReferenceLibrary";
import { baseName } from "@/lib/paths";
import { cn } from "@/lib/utils";

/**
 * What a request can take as references, to pick with a click: what is pinned in this project, the images here and
 * their earlier versions, what requests here were given before, and pinned folders, each showing its images and those
 * in its folders, or opening the file dialog. Each can be shown large first.
 */
export function ReferenceLibrary({
  open,
  onOpenChange,
  target,
  references,
  room,
  full,
  listing,
  source,
  edited,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** What the request's references are kept under. */
  target: string;
  references: Reference[];
  room: number;
  /** Why the request can take no more references, once it has all it can. */
  full: string | null;
  listing: ImageListing | null;
  /** The image the request edits, which is not offered as a reference to itself. */
  source: string | null;
  /** The version of it the request edits, by its id, which is not offered either; null for the image's file. */
  edited: string | null;
}) {
  // The entry shown large, by its path.
  const [expanded, setExpanded] = useState<string | null>(null);
  const lib = useReferenceLibrary({
    open,
    target,
    references,
    room,
    full,
    listing,
    source,
    edited,
  });

  const entryProps = (entry: ReferenceEntry, at?: string): Shown => ({
    entry,
    label: at === undefined ? entry.name : baseName(at),
    picked: lib.picked.has(entry.path),
    pinned: lib.pins.includes(entry.path),
    blocked: lib.blockedOf(entry),
    onToggle: () => lib.toggle(entry),
    onExpand: () => setExpanded(entry.path),
  });

  const tiles = (list: { entry: ReferenceEntry; at?: string }[]) => (
    <ul className="grid grid-cols-[repeat(auto-fill,minmax(176px,1fr))] gap-3">
      {list.map(({ entry, at }) => (
        <Tile key={entry.path} {...entryProps(entry, at)} />
      ))}
    </ul>
  );

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        title="References"
        resizes="references"
        className="sm:h-[min(64rem,100%)] sm:max-w-300"
      >
        <div className="flex min-h-0 flex-1">
          <ReferenceRail
            shows={lib.shows}
            folders={lib.pinnedFolders}
            onShow={lib.setShowing}
            onChoose={(folder) => void lib.choose(folder)}
            onPinFolder={(kind) => void lib.pinFolder(kind)}
            onUnpinFolder={lib.unpinFolder}
            onMoveFolder={lib.moveFolder}
          />
          <div className="flex min-w-0 flex-1 flex-col">
            <header className="flex h-9 shrink-0 items-center gap-2 border-b border-line pr-1.5 pl-3">
              <span
                title={lib.openedPath ?? undefined}
                className="min-w-0 flex-1 truncate text-label"
              >
                {lib.title}
              </span>
              <label className="flex h-6 w-36 shrink-0 items-center gap-1.5 rounded-sm border border-line-control bg-field pr-1.5 pl-2 focus-within:border-ink focus-within:bg-panel">
                <Icon name="search" className="text-ink-muted" />
                <input
                  type="search"
                  value={lib.query}
                  placeholder="Filter"
                  aria-label={`Filter ${lib.title}`}
                  onChange={(event) => lib.setQuery(event.target.value)}
                  className="min-w-0 flex-1 bg-transparent text-label font-normal outline-none placeholder:text-ink-muted [&::-webkit-search-cancel-button]:hidden"
                />
              </label>
              <Tooltip
                content={lib.asList ? "Show as a grid" : "Show as files"}
              >
                <Button
                  size="sm"
                  icon
                  aria-label={lib.asList ? "Show as a grid" : "Show as files"}
                  onClick={() => lib.setAsList((list) => !list)}
                >
                  <Icon name={lib.asList ? "grid" : "list"} />
                </Button>
              </Tooltip>
              <FolderButtons
                shown={
                  lib.asList
                    ? lib.rows
                        .filter((row) => row.folder)
                        .map((row) => row.open)
                    : lib.groups
                        .filter((folder) => folder.path)
                        .map((folder) => lib.isOpen(folder.path))
                }
                searching={lib.needle !== ""}
                onToggleAll={lib.toggleFolders}
              />
            </header>
            {lib.error && (
              <Notice className="m-2" onDismiss={() => lib.setError(null)}>
                {lib.error}
              </Notice>
            )}
            <div
              className={cn(
                "min-h-0 flex-1 overflow-y-auto",
                lib.asList ? "px-1.5 pb-2" : "p-2.5",
              )}
            >
              {lib.empty === null ? (
                <p className="flex items-center justify-center gap-2 px-1 py-6 text-caption text-ink-muted">
                  <LoadingMark />
                  Looking for images in {lib.title}...
                </p>
              ) : lib.shown.length === 0 ? (
                <p className="px-1 py-6 text-center text-caption text-ink-muted">
                  {lib.empty}
                </p>
              ) : lib.asList ? (
                <>
                  <div
                    className={cn(
                      "flex h-7 items-center gap-2 pr-14 mono-annotation text-ink-muted",
                      lib.nested ? "pl-6.5" : "pl-2",
                    )}
                  >
                    <span className="flex-1">Name</span>
                    <span className="w-24">Size</span>
                    <span className="w-4" />
                  </div>
                  <ul className="flex flex-col gap-px">
                    {lib.tree
                      ? lib.rows.map((row) => {
                          if (row.folder) {
                            return (
                              <FolderRow
                                key={row.path}
                                path={row.path}
                                depth={row.depth}
                                open={row.open}
                                onToggle={() => lib.toggleFolder(row.path)}
                              />
                            );
                          }
                          const entry = lib.byAt.get(row.path);
                          return (
                            entry && (
                              <Row
                                key={entry.path}
                                {...entryProps(entry, row.path)}
                                depth={lib.nested ? row.depth : undefined}
                              />
                            )
                          );
                        })
                      : lib.shown.map((entry) => (
                          <Row key={entry.path} {...entryProps(entry)} />
                        ))}
                  </ul>
                </>
              ) : lib.tree ? (
                <div className="flex flex-col gap-4">
                  {lib.groups.map((folder) => (
                    <section
                      key={folder.path}
                      className="flex flex-col gap-1.5"
                    >
                      {folder.path && (
                        <FolderHeading
                          path={folder.path}
                          open={lib.isOpen(folder.path)}
                          onToggle={() => lib.toggleFolder(folder.path)}
                        />
                      )}
                      {lib.isOpen(folder.path) &&
                        tiles(
                          folder.files.flatMap((at) => {
                            const entry = lib.byAt.get(at);
                            return entry ? [{ entry, at }] : [];
                          }),
                        )}
                    </section>
                  ))}
                </div>
              ) : (
                tiles(lib.shown.map((entry) => ({ entry })))
              )}
              {lib.more !== null && (
                <div className="flex items-center justify-center gap-3 py-4">
                  <span className="mono-annotation text-ink-muted">
                    {lib.items.length} images listed
                  </span>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={lib.loadingMore}
                    onClick={() => void lib.loadMore()}
                  >
                    {lib.loadingMore && <LoadingMark />}
                    Load more
                  </Button>
                </div>
              )}
            </div>
          </div>
        </div>
        <ReferencePreview
          entries={lib.order}
          path={expanded}
          onShow={setExpanded}
          picked={(entry) => lib.picked.has(entry.path)}
          blocked={lib.blockedOf}
          onToggle={lib.toggle}
        />
      </DialogContent>
    </Dialog>
  );
}
