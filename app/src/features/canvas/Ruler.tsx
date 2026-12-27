import { RULER } from "@/features/canvas/useViewportTransform";
import { cn } from "@/lib/utils";

// The pixels between ruler ticks, of which the first that leaves this much room on screen is used.
const TICK_STEPS = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048];
const TICK_ROOM = 56;

/** A ruler along the top or left edge, in the image's pixels, with a tick at each of its edges. */
export function Ruler({
  horizontal,
  origin,
  zoom,
  length,
  extent,
}: {
  horizontal: boolean;
  /** Where the image's edge is in the viewport. */
  origin: number;
  zoom: number;
  /** How long the viewport is along it. */
  length: number;
  /** How long the image is along it, in its pixels. */
  extent: number;
}) {
  const step =
    TICK_STEPS.find((candidate) => candidate * zoom >= TICK_ROOM) ?? 4096;
  const ticks: { at: number; value: number }[] = [];
  const first = Math.ceil((RULER - origin) / (step * zoom));
  for (let index = first; origin + index * step * zoom < length; index += 1) {
    ticks.push({
      at: origin - RULER + index * step * zoom,
      value: index * step,
    });
  }
  const tick = horizontal
    ? "top-0 bottom-0 border-l pt-[3px] pl-1"
    : "right-0 left-0 border-t pt-1 pl-[3px]";
  const place = (at: number) => (horizontal ? { left: at } : { top: at });
  return (
    <div
      aria-hidden
      className={cn(
        "absolute z-20 overflow-hidden bg-panel font-mono text-[10px]/3 font-medium text-ink-muted tabular-nums",
        horizontal
          ? "top-0 right-0 left-5 h-5 border-b border-line"
          : "top-5 bottom-0 left-0 w-5 border-r border-line",
      )}
    >
      {ticks.map(({ at, value }) => (
        <span
          key={value}
          style={place(at)}
          className={cn(
            "absolute",
            tick,
            value === 0 || value === extent
              ? "border-ink-muted text-ink"
              : "border-line-control",
          )}
        >
          <span
            className={cn(
              !horizontal && "block rotate-180 [writing-mode:vertical-rl]",
            )}
          >
            {value}
          </span>
        </span>
      ))}
      <span
        style={place(origin - RULER + extent * zoom)}
        className={cn("absolute border-ink-muted", tick)}
      />
    </div>
  );
}
