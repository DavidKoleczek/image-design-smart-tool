import type { PointerEvent } from "react";

import type { Box, Mark, NewMark } from "@/features/canvas/lib/marks";
import { MarkNoteLabel } from "@/features/canvas/MarkNote";
import { MarkLine, MarkNumber } from "@/features/canvas/Marks";
import { CORNERS, type Corner } from "@/features/canvas/useViewportInteraction";
import { dimensions } from "@/lib/format";
import { cn } from "@/lib/utils";

/** SVG marks, note labels, and the selection box with corner resize handles over the stage. */
export function MarkOverlay({
  marks,
  draft,
  selected,
  selectedBox,
  numbered,
  noting,
  selectable,
  width,
  height,
  zoom,
  room,
  onMoveMark,
  onResizeMark,
}: {
  marks: Mark[];
  draft: NewMark | null;
  selected: Mark | null;
  selectedBox: Box | null;
  numbered: boolean;
  noting: boolean;
  selectable: boolean;
  width: number;
  height: number;
  zoom: number;
  room: number;
  onMoveMark: (mark: Mark) => (event: PointerEvent<Element>) => void;
  onResizeMark: (
    corner: Corner,
  ) => (event: PointerEvent<HTMLSpanElement>) => void;
}) {
  return (
    <>
      <svg
        width={width * zoom}
        height={height * zoom}
        className="pointer-events-none absolute inset-0 overflow-visible"
      >
        {marks.map((mark) => (
          <MarkLine
            key={mark.id}
            mark={mark}
            width={width * zoom}
            height={height * zoom}
            onPress={selectable ? onMoveMark(mark) : undefined}
          />
        ))}
        {numbered &&
          marks.map((mark) => (
            <MarkNumber
              key={mark.id}
              mark={mark}
              width={width * zoom}
              height={height * zoom}
              onPress={selectable ? onMoveMark(mark) : undefined}
            />
          ))}
        {draft && (
          <MarkLine mark={draft} width={width * zoom} height={height * zoom} />
        )}
      </svg>
      {marks
        .filter((mark) => mark.note.trim() && !(noting && mark === selected))
        .map((mark) => (
          <MarkNoteLabel
            key={mark.id}
            mark={mark}
            width={width * zoom}
            height={height * zoom}
            numbered={numbered}
            room={room}
            onPress={selectable ? onMoveMark(mark) : undefined}
          />
        ))}
      {selected && selectedBox && (
        <div
          style={{
            left: selectedBox.x * width * zoom - 1,
            top: selectedBox.y * height * zoom - 1,
            width: selectedBox.w * width * zoom + 2,
            height: selectedBox.h * height * zoom + 2,
          }}
          className="pointer-events-none absolute z-10 border border-accent-ink"
        >
          {(selected.shape === "circle" || selected.shape === "box") &&
            CORNERS.map((corner) => (
              <span
                key={corner}
                onPointerDown={onResizeMark(corner)}
                className={cn(
                  "pointer-events-auto absolute size-1.75 border border-accent-ink bg-panel",
                  corner.includes("t") ? "-top-1" : "-bottom-1",
                  corner.includes("l") ? "-left-1" : "-right-1",
                  corner === "tl" || corner === "br"
                    ? "cursor-nwse-resize"
                    : "cursor-nesw-resize",
                )}
              />
            ))}
          {selectedBox.w > 0.02 && !noting && (
            <span className="absolute -bottom-5.5 left-1/2 -translate-x-1/2 bg-accent px-1.5 py-px mono-annotation whitespace-nowrap text-on-accent">
              {dimensions(
                Math.round(selectedBox.w * width),
                Math.round(selectedBox.h * height),
              )}
            </span>
          )}
        </div>
      )}
    </>
  );
}
