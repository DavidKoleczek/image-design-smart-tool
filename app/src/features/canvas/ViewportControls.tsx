import type { ImageVersion } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Tooltip } from "@/components/ui/tooltip";
import { ValueField } from "@/components/ui/value-field";
import {
  BRUSH,
  clearMarks,
  clearMask,
  openNote,
  setBrush,
  setColor,
  setNumbered,
  updateMark,
} from "@/features/canvas/lib/canvas";
import { showFrame } from "@/features/canvas/lib/frames";
import {
  MARK_COLORS,
  type Mark,
  type MarkColor,
} from "@/features/canvas/lib/marks";
import { cn } from "@/lib/utils";

/** Controls for mark color, number badges, and the picked mark over the viewport's top left. */
export function MarkupBar({
  imageName,
  color,
  numbered,
  marksCount,
  selected,
  noting,
  onDeleteSelected,
}: {
  imageName: string;
  color: MarkColor;
  numbered: boolean;
  marksCount: number;
  selected: Mark | null;
  noting: boolean;
  onDeleteSelected: () => void;
}) {
  return (
    <div
      onPointerDown={(event) => event.stopPropagation()}
      className="absolute top-8 left-8 z-30 flex min-h-8 cursor-default items-center gap-2 rounded-md border border-line bg-panel px-2 py-0.75"
    >
      <span className="text-label text-ink-muted">
        {selected ? `Mark ${selected.id}` : "Mark color"}
      </span>
      {MARK_COLORS.map((each) => (
        <Tooltip key={each.id} content={each.id}>
          <button
            type="button"
            aria-label={each.id}
            aria-pressed={(selected?.color ?? color) === each.id}
            style={{ background: each.hex }}
            onClick={() => {
              setColor(each.id);
              if (selected) {
                updateMark(imageName, selected.id, (mark) => ({
                  ...mark,
                  color: each.id,
                }));
              }
            }}
            className="size-3.5 shrink-0 rounded-sm border border-line-control aria-pressed:outline-2 aria-pressed:outline-offset-1 aria-pressed:outline-ink"
          />
        </Tooltip>
      ))}
      <span aria-hidden className="h-4 w-px bg-line" />
      <Tooltip content="Draw each mark's number beside it, here and on what the model gets">
        <label
          className={cn(
            "flex items-center gap-1.5 text-label",
            numbered ? "text-ink" : "text-ink-muted",
          )}
        >
          <input
            type="checkbox"
            checked={numbered}
            onChange={(event) => setNumbered(event.target.checked)}
            className="m-0 size-3.5 accent-(--accent)"
          />
          Numbers
        </label>
      </Tooltip>
      {selected && (
        <Tooltip content={selected.note ? "Edit its note" : "Add a note"}>
          <Button
            size="sm"
            icon
            aria-label={selected.note ? "Edit its note" : "Add a note"}
            aria-pressed={noting}
            onClick={() => openNote(imageName, selected.id)}
          >
            <Icon name="rename" />
          </Button>
        </Tooltip>
      )}
      {selected && (
        <Tooltip content="Delete mark" keys="Del">
          <Button
            size="sm"
            icon
            aria-label="Delete mark"
            onClick={onDeleteSelected}
          >
            <Icon name="delete" />
          </Button>
        </Tooltip>
      )}
      {!selected && marksCount > 1 && (
        <Button size="sm" onClick={() => clearMarks(imageName)}>
          Clear all
        </Button>
      )}
    </div>
  );
}

/** Banner shown when an animation's marks sit on another frame than the one in view. */
export function MarkedFrameBanner({
  imageName,
  frame,
}: {
  imageName: string;
  frame: number;
}) {
  return (
    <div
      onPointerDown={(event) => event.stopPropagation()}
      className="absolute top-8 left-8 z-30 flex min-h-8 cursor-default items-center gap-2 rounded-md border border-line bg-panel px-2 py-0.75"
    >
      <span className="text-label text-ink-muted">
        Marks are on frame {frame + 1}
      </span>
      <Button size="sm" onClick={() => showFrame(imageName, frame)}>
        Go to frame
      </Button>
    </div>
  );
}

/** Brush size and clear controls for painting a mask over the viewport's top left. */
export function MaskBar({
  imageName,
  brush,
  painted,
}: {
  imageName: string;
  brush: number;
  painted: number;
}) {
  return (
    <div
      onPointerDown={(event) => event.stopPropagation()}
      className="absolute top-8 left-8 z-30 flex min-h-8 cursor-default items-center gap-2 rounded-md border border-line bg-panel px-2 py-0.75"
    >
      <ValueField
        label="Brush"
        className="w-37"
        value={brush}
        min={BRUSH.min}
        max={BRUSH.max}
        step={BRUSH.step}
        unit="px"
        onChange={setBrush}
      />
      <Button
        size="sm"
        disabled={painted === 0}
        onClick={() => clearMask(imageName)}
      >
        Clear mask
      </Button>
    </div>
  );
}

/** Zoom and before/after compare controls over the viewport's top right. */
export function ZoomBar({
  zoom,
  before,
  compared,
  onZoomIn,
  onZoomOut,
  onFit,
  onToggleCompare,
}: {
  zoom: number;
  before: ImageVersion | null;
  compared: ImageVersion | null;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFit: () => void;
  onToggleCompare: () => void;
}) {
  return (
    <div
      onPointerDown={(event) => event.stopPropagation()}
      className="absolute top-8 right-3 z-30 flex cursor-default items-center gap-1 rounded-md border border-line bg-panel p-0.75"
    >
      <Tooltip content="Zoom out" keys="-">
        <Button size="sm" icon aria-label="Zoom out" onClick={onZoomOut}>
          <Icon name="minus" />
        </Button>
      </Tooltip>
      <span className="min-w-10 text-center mono-value">
        {Math.round(zoom * 100)}%
      </span>
      <Tooltip content="Zoom in" keys="+">
        <Button size="sm" icon aria-label="Zoom in" onClick={onZoomIn}>
          <Icon name="add" />
        </Button>
      </Tooltip>
      <Tooltip content="Fit" keys="F">
        <Button size="sm" icon aria-label="Fit" onClick={onFit}>
          <Icon name="fit" />
        </Button>
      </Tooltip>
      <span aria-hidden className="mx-0.5 h-4 w-px bg-line" />
      <Tooltip
        content={before ? `Compare with ${before.id}` : "Compare"}
        keys="C"
      >
        <Button
          size="sm"
          icon
          aria-label="Compare with the version before"
          aria-pressed={compared !== null}
          disabled={before === null}
          onClick={onToggleCompare}
        >
          <Icon name="compare" />
        </Button>
      </Tooltip>
    </div>
  );
}
