import { useMemo, useState } from "react";

import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Tooltip } from "@/components/ui/tooltip";
import {
  setLoop,
  showFrame,
  togglePlayback,
  useLoop,
  usePlaybackTimer,
  type Playback,
} from "@/features/canvas/lib/frames";
import { TimelineTrack } from "@/features/canvas/TimelineTrack";
import type { Picture } from "@/features/images/lib/pictures";
import { useShortcuts } from "@/lib/shortcuts";

// The widest a frame is drawn before the timeline is zoomed in, and the widest it gets when it is.
const FRAME_WIDTH = 72;
const FRAME_WIDEST = 160;
const ZOOM_STEP = 1.5;
// What the frames are inset from each side of the pane.
const INSET = 12;

/**
 * An animation over time: the controls that play it and step through it, then a ruler in seconds, each frame as wide
 * as it lasts, and a playhead. A handful of frames reads as a strip of them; many thin to slivers until the timeline
 * is zoomed in. It also plays the animation, moving on to each frame once the one before has had its time.
 */
export function Timeline({
  of,
  count,
  playback,
  durations,
  marked,
  open,
}: {
  /** The animation as a whole, whose frames these are. */
  of: Picture;
  count: number;
  playback: Playback;
  /** How long each frame shows, in milliseconds; null until it is read. */
  durations: number[] | null;
  /** The frame the marks for the next request are on; null when it has none. */
  marked: number | null;
  /** Whether the frames show under the controls; folded, the controls alone leave the image more room. */
  open: boolean;
}) {
  const [room, setRoom] = useState(0);
  const [zoomed, setZoomed] = useState(1);
  const loop = useLoop();
  const { name, version, key } = of;
  const whole = useMemo<Picture>(
    () => ({ name, version, small: false, preview: null, key }),
    [name, version, key],
  );
  const frames = durations?.length ?? count;
  const at = Math.min(playback.frame, frames - 1);
  const { playing } = playback;

  usePlaybackTimer(whole, playing, at, loop, durations);

  const step = (by: number) => showFrame(name, (at + by + frames) % frames);
  const toggle = () => togglePlayback(name, frames - 1);

  useShortcuts({
    ",": () => step(-1),
    ".": () => step(1),
    " ": toggle,
  });

  const starts: number[] = [];
  let elapsed = 0;
  for (const each of durations ?? []) {
    starts.push(elapsed);
    elapsed += each;
  }
  const total = elapsed || 1;
  const average = total / frames;
  const base = Math.min(
    Math.max(0, room - 2 * INSET) / total,
    FRAME_WIDTH / average,
  );
  const most = Math.max(1, FRAME_WIDEST / (base * average || 1));
  const zoom = Math.min(most, Math.max(1, zoomed));
  // Pixels to a millisecond.
  const scale = base * zoom;
  const start = starts[at] ?? 0;

  return (
    <section
      aria-label="Timeline"
      className="shrink-0 border-t border-line bg-panel"
    >
      <header className="flex h-9 items-center gap-1 pr-2 pl-3 whitespace-nowrap">
        <h2 className="mr-2 text-label">Timeline</h2>
        <Tooltip content="Previous frame" keys="," side="top">
          <Button
            size="sm"
            icon
            aria-label="Previous frame"
            onClick={() => step(-1)}
          >
            <Icon name="step-back" />
          </Button>
        </Tooltip>
        <Tooltip content={playing ? "Pause" : "Play"} keys="Space" side="top">
          <Button
            size="sm"
            icon
            aria-label={playing ? "Pause" : "Play"}
            onClick={toggle}
          >
            <Icon name={playing ? "pause" : "play"} />
          </Button>
        </Tooltip>
        <Tooltip content="Next frame" keys="." side="top">
          <Button
            size="sm"
            icon
            aria-label="Next frame"
            onClick={() => step(1)}
          >
            <Icon name="step-forward" />
          </Button>
        </Tooltip>
        <Tooltip content="Loop" side="top">
          <Button
            size="sm"
            icon
            aria-label="Loop"
            aria-pressed={loop}
            onClick={() => setLoop(!loop)}
          >
            <Icon name="loop" />
          </Button>
        </Tooltip>
        <span className="ml-2 mono-value">
          frame {at + 1} of {frames}
        </span>
        {durations && (
          <span className="ml-2 truncate mono-annotation text-ink-muted">
            {(start / 1000).toFixed(2)} of {(total / 1000).toFixed(2)} s
          </span>
        )}
        <span className="flex-1" />
        {open && (
          <>
            <Tooltip content="Zoom the timeline out" side="top">
              <Button
                size="sm"
                icon
                aria-label="Zoom the timeline out"
                disabled={zoom <= 1}
                onClick={() => setZoomed(Math.max(1, zoom / ZOOM_STEP))}
              >
                <Icon name="minus" />
              </Button>
            </Tooltip>
            <Tooltip content="Zoom the timeline in" side="top">
              <Button
                size="sm"
                icon
                aria-label="Zoom the timeline in"
                disabled={zoom >= most}
                onClick={() => setZoomed(Math.min(most, zoom * ZOOM_STEP))}
              >
                <Icon name="add" />
              </Button>
            </Tooltip>
          </>
        )}
      </header>
      {open && (
        <TimelineTrack
          whole={whole}
          frames={frames}
          at={at}
          durations={durations}
          starts={starts}
          total={total}
          scale={scale}
          marked={marked}
          onRoomChange={setRoom}
        />
      )}
    </section>
  );
}
