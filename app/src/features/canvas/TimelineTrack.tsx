import { useCallback, useEffect, useRef, type PointerEvent } from "react";

import { Tooltip } from "@/components/ui/tooltip";
import { showFrame } from "@/features/canvas/lib/frames";
import {
  framePicture,
  usePicture,
  type Picture,
} from "@/features/images/lib/pictures";
import { cn } from "@/lib/utils";

// The times between ruler ticks, in milliseconds, of which the first that leaves this much room on screen is used.
const TICK_STEPS = [50, 100, 200, 500, 1000, 2000, 5000, 10000, 30000];
const TICK_ROOM = 48;
// What the frames are inset from each side of the pane.
const INSET = 12;
// From this width a frame has room for its number.
const NUMBERED_FROM = 30;

function seconds(ms: number): string {
  return String(Number((ms / 1000).toFixed(2)));
}

function Frame({
  of,
  index,
  left,
  width,
  current,
}: {
  of: Picture;
  index: number;
  left: number;
  width: number;
  current: boolean;
}) {
  const { url } = usePicture(framePicture(of, index, true));
  return (
    // Out of the tab order, since an animation can have hundreds: the keys and the buttons above step through them.
    <button
      type="button"
      tabIndex={-1}
      aria-label={`Frame ${index + 1}`}
      aria-current={current || undefined}
      onClick={() => showFrame(of.name, index)}
      style={{ left, width }}
      className={cn(
        "absolute inset-y-0 cursor-pointer overflow-hidden border-r border-panel bg-field",
        current && "z-1 outline-2 -outline-offset-2 outline-accent-ink",
      )}
    >
      {url && (
        <img
          src={url}
          alt=""
          draggable={false}
          className="pointer-events-none block size-full object-cover"
        />
      )}
      {width >= NUMBERED_FROM && (
        <span
          className={cn(
            "absolute bottom-0.75 left-0.75 px-1 mono-annotation",
            current ? "bg-accent text-on-accent" : "bg-panel/90 text-ink",
          )}
        >
          {index + 1}
        </span>
      )}
    </button>
  );
}

/** The scrollable ruler, frame tiles, marked-frame indicator, scrub track, and playhead under the timeline controls. */
export function TimelineTrack({
  whole,
  frames,
  at,
  durations,
  starts,
  total,
  scale,
  marked,
  onRoomChange,
}: {
  whole: Picture;
  frames: number;
  at: number;
  durations: number[] | null;
  starts: number[];
  total: number;
  scale: number;
  marked: number | null;
  onRoomChange: (width: number) => void;
}) {
  const track = useRef<HTMLDivElement>(null);
  const scrollerElement = useRef<HTMLDivElement | null>(null);
  const { name } = whole;
  const start = starts[at] ?? 0;
  const length = durations?.[at] ?? 0;

  const scroller = useCallback(
    (element: HTMLDivElement | null) => {
      scrollerElement.current = element;
      if (!element) {
        return;
      }
      const observer = new ResizeObserver(() =>
        onRoomChange(element.clientWidth),
      );
      observer.observe(element);
      return () => observer.disconnect();
    },
    [onRoomChange],
  );

  // The frame that shows stays inside the part of the timeline that is scrolled into view.
  useEffect(() => {
    const element = scrollerElement.current;
    if (!element) {
      return;
    }
    const from = start * scale;
    const to = from + length * scale + 2 * INSET;
    if (from < element.scrollLeft) {
      element.scrollLeft = from;
    } else if (to > element.scrollLeft + element.clientWidth) {
      element.scrollLeft = to - element.clientWidth;
    }
  }, [start, length, scale]);

  const frameUnder = (clientX: number): number => {
    const left = track.current?.getBoundingClientRect().left ?? 0;
    const time = (clientX - left) / scale;
    let index = 0;
    while (index + 1 < starts.length && starts[index + 1] <= time) {
      index += 1;
    }
    return index;
  };

  // The drag is followed on the window, so scrubbing keeps going when the pointer leaves the timeline.
  const scrub = (event: PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0 || durations === null) {
      return;
    }
    event.preventDefault();
    showFrame(name, frameUnder(event.clientX));
    const move = (moved: globalThis.PointerEvent) =>
      showFrame(name, frameUnder(moved.clientX));
    const end = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", end);
      window.removeEventListener("pointercancel", end);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
  };

  const tick =
    TICK_STEPS.find((candidate) => candidate * scale >= TICK_ROOM) ?? 60000;
  const ticks: number[] = [];
  for (let time = 0; durations !== null && time <= total; time += tick) {
    ticks.push(time);
  }

  return (
    <div ref={scroller} className="overflow-x-auto px-3 pb-2">
      <div
        ref={track}
        onPointerDown={scrub}
        style={{ width: total * scale }}
        className="relative h-17.5 min-w-full touch-none select-none"
      >
        <div
          aria-hidden
          className="absolute inset-x-0 top-0 h-4 border-b border-line mono-annotation text-ink-muted"
        >
          {ticks.map((time) => (
            <span
              key={time}
              style={{ left: time * scale }}
              className="absolute inset-y-0 border-l border-line-control"
            >
              <span className="absolute top-0 left-1 leading-3.5">
                {seconds(time)}s
              </span>
            </span>
          ))}
        </div>
        {marked !== null && durations && marked < frames && (
          <Tooltip content={`Frame ${marked + 1} has the marks`} side="top">
            <span
              style={{
                left: starts[marked] * scale,
                width: durations[marked] * scale,
              }}
              className="absolute top-4.5 h-1 bg-accent-ink"
            />
          </Tooltip>
        )}
        <div className="absolute inset-x-0 top-6 h-11.5">
          {durations?.map((duration, index) => (
            <Frame
              key={index}
              of={whole}
              index={index}
              left={starts[index] * scale}
              width={duration * scale}
              current={index === at}
            />
          ))}
        </div>
        {durations && (
          <span
            aria-hidden
            style={{ left: start * scale }}
            className="pointer-events-none absolute inset-y-0 z-2 w-px bg-accent-ink before:absolute before:top-0 before:-left-1 before:size-2.25 before:bg-accent-ink"
          />
        )}
      </div>
    </div>
  );
}
