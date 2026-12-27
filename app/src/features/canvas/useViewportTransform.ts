import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type Dispatch,
  type RefObject,
  type SetStateAction,
} from "react";

import type { Box } from "@/features/canvas/lib/marks";

export const RULER = 20;
export const ZOOM = { min: 0.1, max: 16, button: 1.25 };

// What a fitted image leaves free of the viewport, across and down: a share of it, so a small viewport gives the
// image more of its room, within these bounds. The least down still fits the label above the image, and the most
// keeps that label clear of the tools over the viewport's corner.
const FIT_ROOM = {
  x: { share: 0.1, min: 32, max: 96 },
  y: { share: 0.2, min: 60, max: 120 },
};
const LABEL_SHIFT = 8;
// How much one notch of a wheel, and one pixel of a pinch, zooms.
const WHEEL = { notch: 0.0015, pinch: 0.01, line: 33 };

export type View = { zoom: number | null; x: number; y: number };

const FITTED: View = { zoom: null, x: 0, y: 0 };

function room(
  length: number,
  { share, min, max }: { share: number; min: number; max: number },
): number {
  return Math.min(max, Math.max(min, length * share));
}

function clamped(zoom: number, fit: number): number {
  return Math.min(ZOOM.max, Math.max(Math.min(ZOOM.min, fit), zoom));
}

export type ViewportTransform = {
  host: (element: HTMLDivElement | null) => (() => void) | void;
  hostElement: RefObject<HTMLDivElement | null>;
  box: { width: number; height: number };
  view: View;
  setView: Dispatch<SetStateAction<View>>;
  zoom: number;
  left: number;
  top: number;
  zoomBy: (factor: number) => void;
  fitIt: () => void;
  focusBox: (area: Box) => void;
};

/** Fit, zoom, pan, and wheel zoom-at-pointer geometry for the canvas viewport. */
export function useViewportTransform({
  width,
  height,
  hasFile,
}: {
  width: number;
  height: number;
  hasFile: boolean;
}): ViewportTransform {
  const [box, setBox] = useState({ width: 0, height: 0 });
  const [view, setView] = useState(FITTED);
  // A new image is fitted once its first file comes, whatever was done to the view while it was made.
  const [hadFile, setHadFile] = useState(hasFile);
  if (hasFile !== hadFile) {
    setHadFile(hasFile);
    if (hasFile) {
      setView(FITTED);
    }
  }

  const fit =
    width > 0 && height > 0 && box.width > 0
      ? Math.min(
          ZOOM.max,
          Math.max(
            0.01,
            Math.min(
              (box.width - RULER - room(box.width, FIT_ROOM.x)) / width,
              (box.height - RULER - room(box.height, FIT_ROOM.y)) / height,
            ),
          ),
        )
      : 1;
  const zoom = view.zoom ?? fit;
  const left = Math.round(
    RULER + (box.width - RULER - width * zoom) / 2 + view.x,
  );
  const top = Math.round(
    RULER + (box.height - RULER - height * zoom) / 2 + LABEL_SHIFT + view.y,
  );

  // What the wheel listener reads, which is attached once and so cannot see a render's own values.
  const geometry = useRef({ zoom, left, top, box, width, height, fit });
  useEffect(() => {
    geometry.current = { zoom, left, top, box, width, height, fit };
  });

  const hostElement = useRef<HTMLDivElement | null>(null);
  const host = useCallback((element: HTMLDivElement | null) => {
    hostElement.current = element;
    if (!element) {
      return;
    }
    const observer = new ResizeObserver(([entry]) =>
      setBox({
        width: entry.contentRect.width,
        height: entry.contentRect.height,
      }),
    );
    observer.observe(element);
    // Not React's onWheel, which is passive: a pinch would also zoom the page.
    const onWheel = (event: WheelEvent) => {
      if (event.target instanceof HTMLTextAreaElement) {
        return;
      }
      event.preventDefault();
      const now = geometry.current;
      if (now.width === 0) {
        return;
      }
      const rect = element.getBoundingClientRect();
      const at = { x: event.clientX - rect.left, y: event.clientY - rect.top };
      const delta =
        event.deltaMode === WheelEvent.DOM_DELTA_LINE
          ? event.deltaY * WHEEL.line
          : event.deltaY;
      const next = clamped(
        now.zoom *
          Math.exp(-delta * (event.ctrlKey ? WHEEL.pinch : WHEEL.notch)),
        now.fit,
      );
      // The pixel under the pointer stays under it.
      const pixel = {
        x: (at.x - now.left) / now.zoom,
        y: (at.y - now.top) / now.zoom,
      };
      setView({
        zoom: next,
        x:
          at.x -
          pixel.x * next -
          RULER -
          (now.box.width - RULER - now.width * next) / 2,
        y:
          at.y -
          pixel.y * next -
          RULER -
          (now.box.height - RULER - now.height * next) / 2 -
          LABEL_SHIFT,
      });
    };
    element.addEventListener("wheel", onWheel, { passive: false });
    return () => {
      observer.disconnect();
      element.removeEventListener("wheel", onWheel);
    };
  }, []);

  const zoomBy = (factor: number) =>
    setView((current) => ({
      ...current,
      zoom: clamped((current.zoom ?? fit) * factor, fit),
    }));
  const fitIt = () => setView(FITTED);

  /** Bring `area` into view when the canvas is zoomed past it. */
  const focusBox = (area: Box) => {
    const x = left + (area.x + area.w / 2) * width * zoom;
    const y = top + (area.y + area.h / 2) * height * zoom;
    const seen =
      x > RULER + 24 &&
      x < box.width - 24 &&
      y > RULER + 24 &&
      y < box.height - 24;
    if (!seen) {
      setView((current) => ({
        ...current,
        x: current.x + (RULER + box.width) / 2 - x,
        y: current.y + (RULER + box.height) / 2 - y,
      }));
    }
  };

  return {
    host,
    hostElement,
    box,
    view,
    setView,
    zoom,
    left,
    top,
    zoomBy,
    fitIt,
    focusBox,
  };
}
