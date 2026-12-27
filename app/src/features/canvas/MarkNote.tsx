import {
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type PointerEvent,
  type SyntheticEvent,
} from "react";

import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
import { numberPlace, type Box, type Mark } from "@/features/canvas/lib/marks";

// How large an open note is, about as tall as it is with two lines written, to decide which side of its mark it fits.
const NOTE = { width: 264, height: 96 };
const GAP = 8;
// What a mark's number takes over the mark.
const NUMBER_ROOM = 24;
// A note's label is at most this wide, and goes on the other side of the number once it has less than the least.
const LABEL = { most: 224, least: 160 };

/** Where an open note goes in the viewport: below its mark, else above, beside, or over its foot. */
function notePlace(
  mark: Box,
  room: { width: number; height: number },
  edge: number,
): CSSProperties {
  const across = (x: number) =>
    Math.max(edge + GAP, Math.min(x, room.width - NOTE.width - GAP));
  const down = (y: number) =>
    Math.max(edge + GAP, Math.min(y, room.height - NOTE.height - GAP));
  const right = mark.x + mark.w;
  const bottom = mark.y + mark.h;
  if (room.height - bottom - 2 * GAP >= NOTE.height) {
    return { left: across(mark.x), top: down(bottom + GAP) };
  }
  if (mark.y - edge - NUMBER_ROOM - 2 * GAP >= NOTE.height) {
    return {
      left: across(mark.x),
      bottom: Math.max(GAP, room.height - mark.y + NUMBER_ROOM + GAP),
    };
  }
  if (room.width - right - 2 * GAP >= NOTE.width) {
    return { left: right + GAP, top: down(mark.y) };
  }
  if (mark.x - edge - 2 * GAP >= NOTE.width) {
    return { left: mark.x - GAP - NOTE.width, top: down(mark.y) };
  }
  return { left: across(mark.x), bottom: GAP };
}

/** Keeps a press on the note from the canvas under it, which would draw there and take the focus. */
function keep(event: SyntheticEvent) {
  event.stopPropagation();
}

/**
 * A mark's note while it is open, over the canvas beside the mark. Enter or Esc closes it, and a mark with nothing
 * written stays as it is.
 */
export function MarkNote({
  mark,
  place,
  room,
  edge,
  onChange,
  onDone,
  onDelete,
}: {
  mark: Mark;
  /** The part of the viewport the mark covers. */
  place: Box;
  /** The viewport's size. */
  room: { width: number; height: number };
  /** What the viewport's rulers take at its top and left. */
  edge: number;
  onChange: (note: string) => void;
  onDone: () => void;
  onDelete: () => void;
}) {
  // The keys that delete the mark picked still do until something is written, so a mark just drawn goes as fast.
  const [untouched, setUntouched] = useState(mark.note === "");
  const onKeyDown = (event: KeyboardEvent) => {
    if (
      (event.key === "Enter" &&
        !event.shiftKey &&
        !event.nativeEvent.isComposing) ||
      event.key === "Escape"
    ) {
      event.preventDefault();
      onDone();
    } else if (
      untouched &&
      (event.key === "Delete" || event.key === "Backspace")
    ) {
      event.preventDefault();
      onDelete();
    }
  };
  return (
    <div
      role="group"
      aria-label={`Note on mark ${mark.id}`}
      style={{ ...notePlace(place, room, edge), width: NOTE.width }}
      onPointerDown={keep}
      onMouseDown={keep}
      className="absolute z-40 cursor-auto rounded-lg bg-raised p-1.5 shadow-popover"
    >
      <textarea
        autoFocus
        value={mark.note}
        onFocus={({ currentTarget: field }) =>
          field.setSelectionRange(field.value.length, field.value.length)
        }
        onChange={(event) => {
          setUntouched(false);
          onChange(event.target.value);
        }}
        onKeyDown={onKeyDown}
        rows={2}
        placeholder="What should change here?"
        aria-label={`What should change at mark ${mark.id}`}
        className="block field-sizing-content max-h-32 min-h-12 w-full resize-none rounded-sm bg-transparent px-1.5 py-1 text-ink outline-none select-text placeholder:text-ink-muted"
      />
      <div className="mt-1 flex items-center gap-1.5">
        <Button size="sm" onClick={onDelete}>
          Delete
        </Button>
        <span className="flex-1" />
        <Kbd>Enter</Kbd>
        <Button variant="primary" size="sm" onClick={onDone}>
          {mark.note.trim() ? "Done" : "No note"}
        </Button>
      </div>
    </div>
  );
}

/** What is written at a mark, in a line beside its number, on an image drawn `width` by `height`. */
export function MarkNoteLabel({
  mark,
  width,
  height,
  numbered,
  room,
  onPress,
}: {
  mark: Mark;
  width: number;
  height: number;
  /** Whether the mark's number shows. */
  numbered: boolean;
  /** How far right of the image's left edge the viewport goes. */
  room: number;
  /** Picks the mark up, when it can be. */
  onPress?: (event: PointerEvent<HTMLElement>) => void;
}) {
  const number = numberPlace(mark, width, height);
  const from = numbered ? number.x + number.across + 3 : number.x;
  const free = room - from - GAP;
  const back = numbered ? number.x - 3 : number.x + number.across;
  return (
    <span
      onPointerDown={onPress}
      style={{
        top: number.y,
        height: number.side,
        lineHeight: `${number.side}px`,
        ...(free >= LABEL.least
          ? { left: from, maxWidth: Math.min(LABEL.most, free) }
          : { right: width - back, maxWidth: LABEL.most }),
      }}
      className={`absolute truncate rounded-sm bg-panel px-1.5 text-caption text-ink shadow-popover ${onPress ? "cursor-move" : "pointer-events-none"}`}
    >
      {mark.note.trim()}
    </span>
  );
}
