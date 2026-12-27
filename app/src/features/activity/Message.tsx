import { useState, type ReactNode } from "react";

import { ExpandableThumb, ImageViewer } from "@/components/ImageViewer";
import type { Block, Chip } from "@/features/activity/lib/threadTypes";
import { markColor } from "@/features/canvas/lib/marks";
import { osBaseName } from "@/lib/paths";
import { cn } from "@/lib/utils";

/** A mark a message carried: its number in the mark's color, and what was written at it, or its shape. */
export function MarkChip({
  chip,
  children,
}: {
  chip: Extract<Chip, { kind: "mark" }>;
  /** What comes last in it, such as a button that takes it off a message not yet sent. */
  children?: ReactNode;
}) {
  const color = markColor(chip.color);
  return (
    <span className="inline-flex h-6 max-w-full items-center gap-1.5 rounded-sm border border-line bg-panel pr-1.5 pl-0.5">
      <span
        style={{ background: color.hex, color: color.on }}
        className="grid size-4.5 shrink-0 place-items-center rounded-sm mono-annotation"
      >
        {chip.number}
      </span>
      {chip.note ? (
        <span title={chip.note} className="min-w-0 truncate text-caption">
          {chip.note}
        </span>
      ) : (
        <span className="mono-annotation">{chip.shape}</span>
      )}
      {children}
    </span>
  );
}

/**
 * What someone asked of the drawing, or told its agent while it worked, with the marks and references it carried. A
 * reference shows large once clicked.
 */
export function Message({
  block,
}: {
  block: Extract<Block, { kind: "message" }>;
}) {
  const marks = block.chips.filter((chip) => chip.kind === "mark");
  const references = block.chips.filter((chip) => chip.kind === "reference");
  const [shown, setShown] = useState<string | null>(null);
  return (
    <li className="flex max-w-[86%] shrink-0 flex-col items-end gap-1 self-end">
      <span className="text-caption text-ink-muted">{block.sender}</span>
      <p
        className={cn(
          "rounded-lg border bg-field px-3 py-1.5 wrap-break-word whitespace-pre-wrap",
          block.steering ? "border-line-control" : "border-line",
        )}
      >
        {block.text}
      </p>
      {block.chips.length > 0 && (
        <div className="flex flex-wrap items-end justify-end gap-1">
          {marks.map((chip, index) => (
            <MarkChip key={index} chip={chip} />
          ))}
          {references.map((chip) => (
            <ExpandableThumb
              key={chip.path}
              path={chip.path}
              label={chip.label}
              onExpand={() => setShown(chip.path)}
              className="size-16"
            />
          ))}
        </div>
      )}
      <ImageViewer
        items={references.map((chip) => ({
          path: chip.path,
          name: osBaseName(chip.path),
        }))}
        path={shown}
        onShow={setShown}
      />
      {block.failed && (
        <span className="text-caption text-danger">
          Not delivered. {block.failed}
        </span>
      )}
    </li>
  );
}
