import { Activity, useEffect, useRef, useState } from "react";
import { usePanelRef } from "react-resizable-panels";

import { paneLayout, useBreakpoint } from "@/app/layout";
import { Panes } from "@/app/Panes";
import { updateSettings, useSettings } from "@/app/settings";
import { ShortcutsDialog } from "@/app/ShortcutsDialog";
import { loadAppState } from "@/app/state";
import { StatusBar } from "@/app/StatusBar";
import {
  activateTab,
  bringUp,
  closeAllTabs,
  closeOtherTabs,
  closeTab,
  closeTabsAfter,
  keepTab,
  keyOf,
  moveTab,
  openImage,
  openNew,
  openTabs,
  updateTab,
  useTabs,
} from "@/app/tabs";
import { TabStrip } from "@/app/TabStrip";
import { TabView } from "@/app/TabView";
import { TopBar, type NarrowPane, type Pane } from "@/app/TopBar";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { Segmented } from "@/components/ui/segmented";
import { fitTool, type CanvasMode } from "@/features/canvas/lib/canvas";
import { useGuidance } from "@/features/canvas/lib/guidance";
import { DeleteDialog, RenameDialog } from "@/features/images/ImageMenu";
import { ImagesPane } from "@/features/images/ImagesPane";
import { ImageSwitcher } from "@/features/images/ImageSwitcher";
import { useImages } from "@/features/images/lib/images";
import type { Entry } from "@/features/images/lib/tree";
import { viewed } from "@/features/images/lib/viewed";
import { addEntries, referencesOf } from "@/features/references/lib/store";
import { draftOf, updateDraft, useDraft } from "@/features/request/lib/drafts";
import { folderIn } from "@/features/request/lib/naming";
import { KeyDialog } from "@/features/settings/KeyDialog";
import { requestDisplayMode } from "@/lib/host";
import { folderOf } from "@/lib/paths";
import { renamed } from "@/lib/renames";
import { useShortcuts } from "@/lib/shortcuts";
import { cn } from "@/lib/utils";

export type Display = { fullscreen: boolean; expandable: boolean };

/** The images of the workspace the app shows, the tabs open on them, and their requests. */
export function WorkspaceShell({ display }: { display: Display }) {
  const [root, breakpoint, width] = useBreakpoint();
  const [narrowPane, setNarrowPane] = useState<NarrowPane>("image");
  const [shortcuts, setShortcuts] = useState(false);
  const { listing, error, brought, refresh } = useImages();
  const { tabs, active, current: tab } = useTabs();
  const images = new Map(
    (listing?.images ?? []).map((each) => [each.name, each]),
  );
  // The tab in view, whose image and mode the bars around the tabs show.
  const image = tab?.image ? (images.get(tab.image) ?? null) : null;
  const { shown } = viewed(image, tab?.version ?? null);
  const { blocks, masks, mode } = useGuidance(tab, image, shown);
  const draft = useDraft(tab ? keyOf(tab) : "");
  // The folder the new image in view goes in, which Your images shows it in.
  const creating =
    listing !== null && tab?.image === null && listing.images.length > 0
      ? folderIn(listing, draft.folder)
      : null;
  const [renaming, setRenaming] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<Entry[] | null>(null);
  const search = useRef<HTMLInputElement>(null);
  // The folder a new image goes in by default: the one selected in Your images, or the one its selection is in.
  const here = useRef<string | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let current = true;
    void loadAppState().then(() => {
      if (current) {
        setReady(true);
      }
    });
    return () => {
      current = false;
    };
  }, []);
  useEffect(() => {
    if (listing !== null && ready) {
      openTabs(listing);
    }
  }, [listing, ready]);
  useEffect(() => {
    if (brought !== null) {
      bringUp(brought);
    }
  }, [brought]);
  useEffect(() => {
    if (mode !== null) {
      fitTool(mode);
    }
  }, [mode, active]);

  const { settings } = useSettings();
  const panes = { images: usePanelRef(), request: usePanelRef() };
  // A pane opened or closed from the top bar, which the next layout change saves like a drag.
  const toggled = useRef(false);

  const layoutKey = breakpoint === "wide" ? "wide" : "medium";
  const layout = settings[layoutKey];

  const saveLayout = (pane: Pane, size: number, user: boolean) => {
    if (!user && !toggled.current) {
      return;
    }
    toggled.current = false;
    updateSettings((current) => ({
      ...current,
      [layoutKey]: {
        ...current[layoutKey],
        [pane]: paneLayout(size, current[layoutKey][pane]),
      },
    }));
  };

  const togglePane = (pane: Pane) => {
    const panel = panes[pane].current;
    if (!panel) {
      return;
    }
    toggled.current = true;
    if (panel.isCollapsed()) {
      panel.expand();
    } else {
      panel.collapse();
    }
  };

  const pickMode = (picked: CanvasMode) => {
    if (tab && blocks[picked] === null) {
      updateTab(tab.id, { mode: picked });
      keepTab(tab.id);
    }
  };

  const newFolder = (): string =>
    here.current ??
    (tab?.image ? folderOf(tab.image) : folderIn(listing, draft.folder));

  const startNew = (folder?: string): string => {
    const where = folder ?? newFolder();
    if (tab && tab.image === null) {
      const key = keyOf(tab);
      const currentDraft = draftOf(key);
      if (
        currentDraft.prompt.trim() === "" &&
        currentDraft.name === null &&
        referencesOf(key).length === 0
      ) {
        updateDraft(key, { folder: where });
        return key;
      }
    }
    return keyOf(openNew(where));
  };

  const refer = (name: string, key: string) => {
    const added = images.get(name);
    if (added) {
      addEntries(key, [{ name: added.name, path: added.path }], Infinity);
    }
  };

  useShortcuts({
    "1": () => pickMode("markup"),
    "2": () => pickMode("mask"),
    "[": () => breakpoint === "wide" && togglePane("images"),
    "]": () => breakpoint !== "narrow" && togglePane("request"),
    n: () => startNew(),
    "/": () => {
      if (breakpoint !== "wide") {
        return;
      }
      const pane = panes.images.current;
      if (pane?.isCollapsed()) {
        toggled.current = true;
        pane.expand();
      }
      requestAnimationFrame(() => search.current?.focus());
    },
    "?": () => setShortcuts(true),
  });

  const picking = {
    onSelect: (name: string) => openImage(name),
    onOpenTab: (name: string) => openImage(name, "keep"),
    onUseInNew: (name: string) => refer(name, startNew()),
    onAddReference: (name: string) => tab && refer(name, keyOf(tab)),
    source: image?.name ?? null,
  };
  const narrow = breakpoint === "narrow" ? narrowPane : null;
  const work = (
    <div className="flex h-full min-h-0 min-w-0 flex-1 flex-col">
      <TabStrip
        tabs={tabs}
        active={active}
        images={images}
        onActivate={activateTab}
        onKeep={keepTab}
        onClose={closeTab}
        onCloseOthers={closeOtherTabs}
        onCloseAfter={closeTabsAfter}
        onCloseAll={closeAllTabs}
        onMove={moveTab}
        onNew={() => startNew()}
      />
      {tabs.map((each) => (
        <Activity
          key={each.id}
          mode={each.id === active ? "visible" : "hidden"}
        >
          <TabView
            tab={each}
            active={each.id === active}
            listing={listing}
            error={error}
            wide={breakpoint === "wide"}
            narrow={narrow}
            layout={layout}
            width={width}
            requestPanel={panes.request}
            onLayout={(size, user) => saveLayout("request", size, user)}
            onUseInNew={picking.onUseInNew}
            onRefresh={refresh}
          />
        </Activity>
      ))}
    </div>
  );

  return (
    <div
      ref={root}
      className={cn(
        "flex flex-col overflow-hidden bg-canvas text-ink",
        display.fullscreen ? "h-dvh" : "h-140",
      )}
    >
      <TopBar
        breakpoint={breakpoint}
        image={image}
        switcher={
          <ImageSwitcher
            listing={listing}
            image={image}
            onNew={() => startNew()}
            onRename={setRenaming}
            onDelete={(name) => setDeleting([{ path: name, folder: false }])}
            {...picking}
          />
        }
        panes={{ images: layout.images.open, request: layout.request.open }}
        onTogglePane={togglePane}
        narrowPane={narrowPane}
        onNarrowPane={setNarrowPane}
        onNew={() => startNew()}
        onExpand={
          display.expandable
            ? () => void requestDisplayMode("fullscreen")
            : undefined
        }
        onShortcuts={() => setShortcuts(true)}
        center={
          masks && (
            <Segmented<CanvasMode>
              label="Canvas mode"
              value={mode}
              onChange={pickMode}
              options={[
                {
                  value: "markup",
                  label: "Markup",
                  icon: "mark",
                  disabled: blocks.markup ?? undefined,
                },
                {
                  value: "mask",
                  label: "Mask",
                  icon: "area",
                  disabled: blocks.mask ?? undefined,
                },
              ]}
            />
          )
        }
      />
      <main className="flex min-h-0 flex-1">
        <ErrorBoundary what="This view" className="m-4 flex-1">
          {breakpoint === "wide" ? (
            <Panes
              layout={layout}
              width={width}
              imagesPanel={panes.images}
              images={
                <ImagesPane
                  listing={listing}
                  current={image?.name ?? null}
                  creating={creating}
                  search={search}
                  hereRef={here}
                  onNew={startNew}
                  newFolder={newFolder}
                  onRemove={setDeleting}
                  onChanged={refresh}
                  {...picking}
                />
              }
              tabs={work}
              onChanged={(size, user) => saveLayout("images", size, user)}
            />
          ) : (
            work
          )}
        </ErrorBoundary>
      </main>
      {breakpoint === "wide" && display.fullscreen && (
        <StatusBar listing={listing} image={image} shown={shown} />
      )}
      <ShortcutsDialog open={shortcuts} onOpenChange={setShortcuts} />
      <KeyDialog />
      <RenameDialog
        name={renaming}
        onClose={() => setRenaming(null)}
        onRenamed={(name) => {
          if (renaming !== null) {
            renamed(renaming, name);
          }
          void refresh();
        }}
      />
      <DeleteDialog entries={deleting} onClose={() => setDeleting(null)} />
    </div>
  );
}
