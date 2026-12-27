import { Activity, useEffect, type RefObject } from "react";
import type { PanelImperativeHandle } from "react-resizable-panels";

import type { AppLayout, AppMethod, ImageListing } from "@/api/types";
import { TabPanes } from "@/app/Panes";
import { updateAppState } from "@/app/state";
import {
  createdIn,
  keepTab,
  keyOf,
  openImage,
  tabPanelId,
  updateTab,
  type Tab,
} from "@/app/tabs";
import type { NarrowPane } from "@/app/TopBar";
import { useRuns } from "@/features/activity/lib/runs";
import { Canvas } from "@/features/canvas/Canvas";
import { useGuides } from "@/features/canvas/lib/canvas";
import { useGuidance } from "@/features/canvas/lib/guidance";
import { viewed } from "@/features/images/lib/viewed";
import { useReferences } from "@/features/references/lib/store";
import { useDraft } from "@/features/request/lib/drafts";
import { RequestPane } from "@/features/request/RequestPane";

/**
 * What one tab shows: its image on the canvas beside its request, or at narrow widths one of them. It stays mounted
 * while another tab is in view, hidden, so everything in it is as it was when it comes back.
 */
export function TabView({
  tab,
  active,
  listing,
  error,
  wide,
  narrow,
  layout,
  width,
  requestPanel,
  onLayout,
  onUseInNew,
  onRefresh,
}: {
  tab: Tab;
  active: boolean;
  listing: ImageListing | null;
  error: string | null;
  wide: boolean;
  narrow: NarrowPane | null;
  layout: AppLayout;
  width: number;
  requestPanel: RefObject<PanelImperativeHandle | null>;
  onLayout: (width: number, user: boolean) => void;
  onUseInNew: (name: string) => void;
  onRefresh: () => Promise<void>;
}) {
  const key = keyOf(tab);
  const image =
    tab.image === null
      ? null
      : (listing?.images.find((each) => each.name === tab.image) ?? null);
  const { shown, before } = viewed(image, tab.version);
  const runs = useRuns(image);
  const { blocks, mode, steering } = useGuidance(tab, image, shown);
  const draft = useDraft(key);
  const references = useReferences(key);
  const guides = useGuides(key, shown?.picture?.key ?? null);
  const worked =
    draft.prompt.trim() !== "" ||
    draft.message.trim() !== "" ||
    guides.marks.length > 0 ||
    guides.painted > 0 ||
    references.length > 0 ||
    tab.version !== null;
  useEffect(() => {
    if (tab.preview && worked) {
      keepTab(tab.id);
    }
  }, [tab.id, tab.preview, worked]);

  const view = (version: string | null) => updateTab(tab.id, { version });
  const changed = async () => {
    keepTab(tab.id);
    await onRefresh();
  };
  const pickMethod = (method: AppMethod) => {
    updateTab(tab.id, { method });
    keepTab(tab.id);
    if (tab.image === null) {
      updateAppState((current) => ({ ...current, method }));
    }
  };

  const missing = tab.image !== null && image === null;
  const canvas = (
    <Canvas
      listing={missing ? null : listing}
      image={image}
      shown={shown}
      before={before}
      runs={runs}
      mode={mode}
      tools={mode ?? "markup"}
      blocked={mode === null ? blocks.markup : null}
      steering={steering}
      error={error}
      folder={draft.folder}
      onView={view}
      onChanged={changed}
    />
  );
  const request = missing ? (
    <div className="h-full bg-panel" />
  ) : (
    <RequestPane
      listing={listing}
      image={image}
      shown={shown}
      runs={runs}
      mode={mode}
      newKey={key}
      method={tab.method}
      onMethod={pickMethod}
      onUseInNew={onUseInNew}
      onCreated={async (name) => {
        await onRefresh();
        if (tab.image === null) {
          createdIn(tab.id, name);
        } else {
          openImage(name, "keep");
        }
      }}
      onChanged={changed}
      onView={view}
    />
  );

  return (
    <div
      role="tabpanel"
      id={tabPanelId(tab)}
      aria-labelledby={`tab-${tab.id}`}
      className="flex min-h-0 min-w-0 flex-1 flex-col"
    >
      {narrow !== null ? (
        <>
          <Activity mode={narrow === "image" ? "visible" : "hidden"}>
            {canvas}
          </Activity>
          <Activity mode={narrow === "request" ? "visible" : "hidden"}>
            {request}
          </Activity>
        </>
      ) : (
        <TabPanes
          wide={wide}
          layout={layout}
          width={width}
          active={active}
          requestPanel={active ? requestPanel : undefined}
          canvas={canvas}
          request={request}
          onChanged={onLayout}
        />
      )}
    </div>
  );
}
