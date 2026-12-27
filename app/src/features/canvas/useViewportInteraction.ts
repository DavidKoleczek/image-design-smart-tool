import {
  useEffect,
  useRef,
  useState,
  type Dispatch,
  type PointerEvent,
  type RefObject,
  type SetStateAction,
} from "react";

import {
  addMark,
  closeNote,
  guidesOf,
  MARK_TOOLS,
  maskCanvas,
  measureMask,
  openNote,
  paintMask,
  selectMark,
  updateMark,
  type CanvasMode,
  type Tool,
} from "@/features/canvas/lib/canvas";
import { pausePlayback } from "@/features/canvas/lib/frames";
import {
  clampPoint,
  moveMark,
  type Box,
  type Mark,
  type MarkColor,
  type MarkShape,
  type NewMark,
  type Point,
} from "@/features/canvas/lib/marks";
import type { View } from "@/features/canvas/useViewportTransform";

// A sketch is usually several strokes. Strokes keep joining the same mark until the pen has rested this long.
const SKETCH_PAUSE_MS = 1500;
// A press that barely moves makes a mark of a size of its own rather than one too small to see, as shares of the image.
const CLICKED = { least: 0.015, box: 0.16, arrow: 0.1, least_arrow: 0.02 };
const SMALLEST = 0.01;
// A stroke shorter than this is a slip of the hand, not the start of a sketch.
const SKETCH_POINTS = 3;
// How far the pointer moves with the button down on a mark before it is moving the mark rather than clicking it.
const SLACK = 4;

export const CORNERS = ["tl", "tr", "bl", "br"] as const;
export type Corner = (typeof CORNERS)[number];

type Drag =
  | { kind: "pan"; x: number; y: number; from: View }
  | { kind: "draw"; start: Point; join: number | null }
  | { kind: "paint"; last: Point }
  | {
      kind: "move";
      id: number;
      last: Point;
      from: { x: number; y: number };
      moved: boolean;
    }
  | { kind: "resize"; id: number; fixed: Point };

/** The mark a drag from `start` to `to` draws. */
function drawn(
  shape: MarkShape,
  color: MarkColor,
  start: Point,
  to: Point,
): NewMark {
  if (shape === "arrow") {
    return { shape, color, tail: start, head: to };
  }
  if (shape === "sketch") {
    return { shape, color, strokes: [[start]] };
  }
  return {
    shape,
    color,
    x: Math.min(start[0], to[0]),
    y: Math.min(start[1], to[1]),
    w: Math.abs(to[0] - start[0]),
    h: Math.abs(to[1] - start[1]),
  };
}

/** A mark as it is kept once drawn: one from a press that barely moved gets a size it can be seen at. */
function finished(mark: NewMark, start: Point): NewMark {
  if (
    (mark.shape === "circle" || mark.shape === "box") &&
    (mark.w < CLICKED.least || mark.h < CLICKED.least)
  ) {
    const [x, y] = clampPoint([
      start[0] - CLICKED.box / 2,
      start[1] - CLICKED.box / 2,
    ]);
    return {
      ...mark,
      x: Math.min(x, 1 - CLICKED.box),
      y: Math.min(y, 1 - CLICKED.box),
      w: CLICKED.box,
      h: CLICKED.box,
    };
  }
  if (
    mark.shape === "arrow" &&
    Math.hypot(mark.head[0] - mark.tail[0], mark.head[1] - mark.tail[1]) <
      CLICKED.least_arrow
  ) {
    return {
      ...mark,
      tail: clampPoint([start[0] - CLICKED.arrow, start[1] + CLICKED.arrow]),
      head: start,
    };
  }
  return mark;
}

/** Pointer drag state machine for panning, drawing marks, multi-stroke sketches, mask painting, and moving or resizing marks. */
export function useViewportInteraction({
  name,
  width,
  height,
  mode,
  guiding,
  tool,
  active,
  color,
  brush,
  marks,
  selected,
  selectedBox,
  animation,
  view,
  setView,
  hostElement,
  stage,
}: {
  name: string;
  width: number;
  height: number;
  mode: CanvasMode | null;
  guiding: CanvasMode | null;
  tool: Tool;
  active: Tool;
  color: MarkColor;
  brush: number;
  marks: Mark[];
  selected: Mark | null;
  selectedBox: Box | null;
  animation: { frame: number; playing: boolean; marked: number | null } | null;
  view: View;
  setView: Dispatch<SetStateAction<View>>;
  hostElement: RefObject<HTMLDivElement | null>;
  stage: RefObject<HTMLDivElement | null>;
}) {
  const [panning, setPanning] = useState(false);
  const [draft, setDraft] = useState<NewMark | null>(null);
  const [cursor, setCursor] = useState<{ x: number; y: number } | null>(null);
  const drag = useRef<Drag | null>(null);
  // The sketch still taking strokes: its number, and how many marks there were when it was made.
  const sketch = useRef<{ id: number; count: number; color: MarkColor } | null>(
    null,
  );
  const pause = useRef<number | undefined>(undefined);

  const drawing = (MARK_TOOLS as readonly string[]).includes(active);
  const painting = active === "brush" || active === "eraser";

  const closeSketch = () => {
    window.clearTimeout(pause.current);
    sketch.current = null;
  };
  // Another tool, color, or mode ends the sketch that was taking strokes.
  useEffect(
    () => () => {
      window.clearTimeout(pause.current);
      sketch.current = null;
    },
    [tool, color, mode],
  );

  /** Where on the image the pointer is, as shares of its width and height, which are outside 0 to 1 beside it. */
  const pointOf = (event: { clientX: number; clientY: number }): Point => {
    const rect = stage.current?.getBoundingClientRect();
    return rect && rect.width > 0
      ? [
          (event.clientX - rect.left) / rect.width,
          (event.clientY - rect.top) / rect.height,
        ]
      : [-1, -1];
  };

  const hold = (event: PointerEvent<Element>) => {
    // Capture can be refused when the pointer is already gone; the drag then simply ends where it is.
    try {
      hostElement.current?.setPointerCapture(event.pointerId);
    } catch {
      // Nothing to hold on to.
    }
  };

  const onPointerDown = (event: PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0 && event.button !== 1) {
      return;
    }
    hold(event);
    const point = pointOf(event);
    const inside =
      point[0] >= 0 && point[0] <= 1 && point[1] >= 0 && point[1] <= 1;
    if (event.button === 0 && inside && drawing) {
      closeNote(name);
      // A mark belongs to the frame it is drawn on, so the animation holds on that frame.
      if (animation?.playing) {
        pausePlayback(name);
      }
      window.clearTimeout(pause.current);
      const open = sketch.current;
      const joins =
        active === "sketch" &&
        open !== null &&
        open.color === color &&
        marks.length === open.count &&
        marks.some((mark) => mark.id === open.id && mark.shape === "sketch");
      drag.current = {
        kind: "draw",
        start: point,
        join: joins && open ? open.id : null,
      };
      setDraft(drawn(active as MarkShape, color, point, point));
      return;
    }
    if (event.button === 0 && inside && painting) {
      drag.current = { kind: "paint", last: point };
      paintMask(
        maskCanvas(name, width, height),
        point,
        point,
        brush,
        width,
        active === "eraser",
      );
      return;
    }
    if (guiding === "markup") {
      selectMark(name, null);
    }
    drag.current = {
      kind: "pan",
      x: event.clientX,
      y: event.clientY,
      from: view,
    };
    setPanning(true);
  };

  const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
    if (painting) {
      const rect = event.currentTarget.getBoundingClientRect();
      setCursor({ x: event.clientX - rect.left, y: event.clientY - rect.top });
    }
    const current = drag.current;
    if (!current) {
      return;
    }
    if (current.kind === "pan") {
      setView({
        ...current.from,
        x: current.from.x + event.clientX - current.x,
        y: current.from.y + event.clientY - current.y,
      });
      return;
    }
    const point = pointOf(event);
    const held = clampPoint(point);
    if (current.kind === "draw") {
      setDraft((mark) =>
        mark === null
          ? null
          : mark.shape === "sketch"
            ? { ...mark, strokes: [[...mark.strokes[0], held]] }
            : drawn(mark.shape, mark.color, current.start, held),
      );
    } else if (current.kind === "paint") {
      paintMask(
        maskCanvas(name, width, height),
        current.last,
        point,
        brush,
        width,
        active === "eraser",
      );
      current.last = point;
    } else if (current.kind === "move") {
      const { x, y } = current.from;
      if (
        !current.moved &&
        Math.hypot(event.clientX - x, event.clientY - y) < SLACK
      ) {
        return;
      }
      current.moved = true;
      const [dx, dy] = [point[0] - current.last[0], point[1] - current.last[1]];
      current.last = point;
      updateMark(name, current.id, (mark) => moveMark(mark, dx, dy));
    } else {
      const [fx, fy] = current.fixed;
      updateMark(name, current.id, (mark) =>
        mark.shape === "circle" || mark.shape === "box"
          ? {
              ...mark,
              x: Math.min(fx, held[0]),
              y: Math.min(fy, held[1]),
              w: Math.max(SMALLEST, Math.abs(held[0] - fx)),
              h: Math.max(SMALLEST, Math.abs(held[1] - fy)),
            }
          : mark,
      );
    }
  };

  const endDrag = () => {
    const current = drag.current;
    drag.current = null;
    setPanning(false);
    if (current?.kind === "paint") {
      measureMask(name);
    }
    if (current?.kind === "move" && !current.moved) {
      openNote(name, current.id);
    }
    if (current?.kind !== "draw" || draft === null) {
      return;
    }
    setDraft(null);
    const mark = finished(draft, current.start);
    const frame = animation?.frame ?? null;
    if (mark.shape !== "sketch") {
      openNote(name, addMark(name, mark, frame));
      return;
    }
    let sketched = current.join;
    if (current.join !== null) {
      const stroke = mark.strokes[0];
      updateMark(name, current.join, (joined) =>
        joined.shape === "sketch"
          ? { ...joined, strokes: [...joined.strokes, stroke] }
          : joined,
      );
    } else if (mark.strokes[0].length > SKETCH_POINTS) {
      sketched = addMark(name, mark, frame);
      sketch.current = { id: sketched, count: sketched, color: mark.color };
    }
    pause.current = window.setTimeout(() => {
      closeSketch();
      // Its note waits until its strokes are done, unless something else was picked meanwhile.
      if (sketched !== null && guidesOf(name).selected === sketched) {
        openNote(name, sketched);
      }
    }, SKETCH_PAUSE_MS);
  };

  const startMove = (mark: Mark) => (event: PointerEvent<Element>) => {
    if (event.button !== 0) {
      return;
    }
    event.stopPropagation();
    hold(event);
    drag.current = {
      kind: "move",
      id: mark.id,
      last: pointOf(event),
      from: { x: event.clientX, y: event.clientY },
      moved: false,
    };
    selectMark(name, mark.id);
  };

  const startResize =
    (corner: Corner) => (event: PointerEvent<HTMLSpanElement>) => {
      if (!selected || !selectedBox) {
        return;
      }
      event.stopPropagation();
      hold(event);
      // The corner across from the one held stays where it is.
      const fixed: Point = [
        corner.includes("l") ? selectedBox.x + selectedBox.w : selectedBox.x,
        corner.includes("t") ? selectedBox.y + selectedBox.h : selectedBox.y,
      ];
      drag.current = { kind: "resize", id: selected.id, fixed };
    };

  return {
    panning,
    draft,
    cursor,
    drawing,
    painting,
    onPointerDown,
    onPointerMove,
    endDrag,
    onPointerLeave: () => setCursor(null),
    startMove,
    startResize,
  };
}
