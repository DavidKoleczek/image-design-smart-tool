import type { AppMethod, ImageListing, ImageSummary } from "@/api/types";
import { useAppState } from "@/app/state";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Segmented } from "@/components/ui/segmented";
import { Tooltip } from "@/components/ui/tooltip";
import { readRunsAgain, type Runs } from "@/features/activity/lib/runs";
import type { CanvasMode } from "@/features/canvas/lib/canvas";
import type { Shown } from "@/features/images/lib/viewed";
import { clearReferences } from "@/features/references/lib/store";
import { DrawPane } from "@/features/request/DrawPane";
import { ImagePane } from "@/features/request/ImagePane";
import { ManualRequestForm } from "@/features/request/ManualRequestForm";
import { updateDraft } from "@/features/request/lib/drafts";
import { useMethods } from "@/features/request/lib/models";
import { closeSheet, openSheet, useSheet } from "@/features/request/lib/sheets";

/** The pane on the right: the way of making an image, and under it what that way asks for. */
export function RequestPane({
  listing,
  image,
  shown,
  runs,
  mode,
  newKey,
  method,
  onMethod,
  onUseInNew,
  onCreated,
  onChanged,
  onView,
}: {
  listing: ImageListing | null;
  /** The image in view, which a request edits; none for a new image. */
  image: ImageSummary | null;
  shown: Shown | null;
  runs: Runs;
  /** What on the canvas guides the request: its marks, or its mask; null when the image takes neither. */
  mode: CanvasMode | null;
  /** What the request for a new image is kept under. */
  newKey: string;
  /** The way the image is made, an image model or drawing an SVG. */
  method: AppMethod;
  onMethod: (method: AppMethod) => void;
  /** Start a new image with the image named as its first reference. */
  onUseInNew: (name: string) => void;
  /** Called with a new image's name once the request that creates it has started. */
  onCreated: (name: string) => Promise<void>;
  /** Called once a request on the image in view has started, so it is listed again. */
  onChanged: () => Promise<void>;
  /** Show the version with this id; null for what the image's file holds. */
  onView: (version: string | null) => void;
}) {
  const { error } = useAppState();
  const { methods, error: unread } = useMethods();
  const drawing = method === "svg";
  const key = image ? image.name : newKey;
  // The editor of an image call, for the image it was opened on; another image in view leaves it.
  const opened = useSheet(key);
  const sheet = drawing ? null : opened;
  const working =
    image?.status === "running" || image?.design?.status === "running";

  const leaveSheet = () => {
    if (sheet?.filled) {
      updateDraft(key, { prompt: "" });
      clearReferences(key);
    }
    closeSheet();
    readRunsAgain();
  };

  return (
    <aside
      aria-label="Conversation"
      className="flex h-full min-w-0 flex-col bg-panel"
    >
      <header className="flex h-10 shrink-0 items-center gap-2 border-b border-line pr-2 pl-3">
        <span className="text-label text-ink-muted">Method</span>
        <Segmented<AppMethod>
          label="Method"
          value={method}
          onChange={onMethod}
          options={[
            { value: "model", label: "Image model" },
            { value: "svg", label: "SVG" },
          ]}
        />
        <span className="flex-1" />
        {methods && !drawing && (
          <Tooltip
            content={
              sheet
                ? "Back to the conversation"
                : "Write the image call yourself, sent with no agent"
            }
            side="bottom"
          >
            <Button
              size="sm"
              aria-pressed={sheet !== null}
              disabled={sheet === null && working}
              onClick={() =>
                sheet
                  ? leaveSheet()
                  : openSheet(key, {
                      title: "Your image call",
                      filled: false,
                    })
              }
              className="min-w-0"
            >
              <Icon name="sliders" />
              <span className="truncate">Write image call</span>
            </Button>
          </Tooltip>
        )}
      </header>
      {error && <Notice className="m-2">{error}</Notice>}
      {unread && <Notice className="m-2">{unread}</Notice>}
      {methods && drawing ? (
        <DrawPane
          key={image?.name ?? ""}
          methods={methods}
          listing={listing}
          image={image}
          shown={shown}
          runs={runs}
          mode={mode}
          newKey={newKey}
          onUseInNew={onUseInNew}
          onCreated={onCreated}
          onChanged={onChanged}
          onView={onView}
        />
      ) : methods && sheet ? (
        <ManualRequestForm
          methods={methods}
          listing={listing}
          image={image}
          shown={shown}
          runs={runs}
          mode={mode}
          newKey={newKey}
          onUseInNew={onUseInNew}
          onCreated={onCreated}
          onChanged={onChanged}
          onView={onView}
          sheet={sheet}
          onBack={leaveSheet}
        />
      ) : methods ? (
        <ImagePane
          key={key}
          methods={methods}
          listing={listing}
          image={image}
          shown={shown}
          runs={runs}
          mode={mode}
          newKey={newKey}
          onCreated={onCreated}
          onChanged={onChanged}
          onView={onView}
          onSheet={(filled) => openSheet(key, filled)}
        />
      ) : (
        <div className="min-h-0 flex-1" />
      )}
    </aside>
  );
}
