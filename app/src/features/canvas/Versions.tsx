import { useEffect, useRef, useState } from "react";

import { restoreImageVersion } from "@/api/images";
import type { ImageMethods, ImageSummary, ImageVersion } from "@/api/types";
import { Thumb } from "@/components/Thumb";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { LoadingMark } from "@/components/ui/loading-mark";
import { Notice } from "@/components/ui/notice";
import { Tooltip } from "@/components/ui/tooltip";
import type { Runs } from "@/features/activity/lib/runs";
import { Export } from "@/features/canvas/Export";
import {
  filePicture,
  versionPicture,
  type Picture,
} from "@/features/images/lib/pictures";
import type { Shown } from "@/features/images/lib/viewed";
import { versionBlock, versionEntry } from "@/features/references/lib/library";
import { toggleEntry, useReferences } from "@/features/references/lib/store";
import { madeBy, useMethods } from "@/features/request/lib/models";
import { isDrawing } from "@/features/request/lib/naming";
import { describe } from "@/lib/errors";
import { dimensions, methodLabel, usageLabel } from "@/lib/format";
import { baseName } from "@/lib/paths";
import { ago, between } from "@/lib/time";
import { cn } from "@/lib/utils";

const PROMPT_SHOWN = 90;

/** What there is to say of what shows: its size, what made it, how long that took and what it used, and when. */
function facts(
  image: ImageSummary,
  shown: Shown,
  runs: Runs,
  methods: ImageMethods | null,
): string[] {
  const version = shown.version;
  const size =
    shown.width !== null && shown.height !== null
      ? [dimensions(shown.width, shown.height)]
      : [];
  const frames = shown.frames > 1 ? [`${shown.frames} frames`] : [];
  if (version === null) {
    const changed = image.modified ? [`changed ${ago(image.modified)}`] : [];
    return [...size, ...frames, ...changed];
  }
  const run = version.run_id !== null ? runs.get(version.run_id) : undefined;
  const usage = run ? usageLabel(run.usage) : null;
  return [
    version.id,
    ...size,
    ...frames,
    ...madeBy(version.method, run?.model ?? null, methods),
    ...(run?.finished ? [between(run.started, run.finished)] : []),
    ...(usage ? [usage] : []),
    ago(version.created),
  ];
}

/** A version as a reference of the request on its image: whether it is one, and why it cannot be. */
type Referring = {
  picked: boolean;
  blocked: string | null;
  onToggle: () => void;
};

function Tile({
  label,
  picture,
  shape,
  viewed,
  held,
  animated,
  about,
  referring,
  onView,
}: {
  label: string;
  picture: Picture | null;
  shape: { width: number | null; height: number | null };
  viewed: boolean;
  /** Whether it is what the image's file holds. */
  held: boolean;
  animated: boolean;
  /** What made it, shown on hover. */
  about: string | null;
  /** For a version, which can be a reference. */
  referring?: Referring;
  onView: () => void;
}) {
  const button = useRef<HTMLButtonElement>(null);
  // The one that shows is brought into the strip, as when a new version lands past its end.
  useEffect(() => {
    if (viewed) {
      button.current?.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }, [viewed]);
  const tile = (
    <button
      type="button"
      aria-current={viewed || undefined}
      onClick={onView}
      ref={button}
      className={cn(
        "flex shrink-0 cursor-default flex-col items-center gap-0.75 rounded-md border px-0.75 pt-0.75 pb-0.5 focus-visible:focus-ring focus-visible:outline-none",
        viewed
          ? "border-accent-ink bg-accent-soft text-ink"
          : "border-transparent text-ink-muted hover:bg-hover",
      )}
    >
      <Thumb
        picture={picture}
        shape={shape}
        animated={animated}
        className="size-14"
      />
      <span className="flex h-4 items-center gap-0.5 mono-annotation">
        {label}
        {held && <Icon name="check" label="In the image's file" />}
      </span>
    </button>
  );
  const told = about ? (
    <Tooltip content={about} side="top">
      {tile}
    </Tooltip>
  ) : (
    tile
  );
  if (!referring) {
    return told;
  }
  const { picked, blocked, onToggle } = referring;
  return (
    <div className="group relative shrink-0">
      {told}
      <button
        type="button"
        aria-pressed={picked}
        aria-disabled={blocked ? true : undefined}
        aria-label={`${picked ? "Remove" : "Add"} ${label} as a reference`}
        title={
          blocked ?? (picked ? "Remove as a reference" : "Add as a reference")
        }
        onClick={() => !blocked && onToggle()}
        className={cn(
          "absolute top-1.5 right-1.5 grid size-5 place-items-center rounded-sm bg-panel/90 focus-visible:focus-ring focus-visible:outline-none",
          picked
            ? "text-accent-ink"
            : "opacity-0 group-focus-within:opacity-100 group-hover:opacity-100",
          !picked &&
            (blocked ? "text-ink-faint" : "text-ink-muted hover:text-ink"),
        )}
      >
        <Icon name="attach" />
      </button>
    </div>
  );
}

/**
 * The versions kept for the image in view, oldest first, under what there is to say of the one that shows. Picking
 * one shows it; Restore puts it back in the image's file. One the file does not hold can be added as a reference of
 * the request on the image. Each version a run has yet to make holds its place.
 */
export function Versions({
  image,
  shown,
  runs,
  pending,
  open,
  onOpenChange,
  onView,
  onRestored,
}: {
  image: ImageSummary;
  shown: Shown;
  runs: Runs;
  /** How many versions the run working on the image has yet to make. */
  pending: number;
  /** Whether the versions show under the header; folded, the header alone leaves the image more room. */
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Show the version with this id; null for what the image's file holds. */
  onView: (version: string | null) => void;
  onRestored: () => Promise<void>;
}) {
  const { methods } = useMethods();
  const [restoring, setRestoring] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // The request on the image is kept under its name, and takes the versions before as references.
  const references = useReferences(image.name);
  const referred = new Set(references.map((reference) => reference.path));
  const edited = shown.file ? null : (shown.version?.id ?? null);
  // A file that holds none of its versions, such as one changed by hand, shows beside them as itself.
  const loose =
    image.current === null &&
    image.modified !== null &&
    image.versions.length > 0;

  const restore = async (version: ImageVersion) => {
    setRestoring(true);
    setError(null);
    try {
      await restoreImageVersion(image.name, version.id);
      await onRestored();
      onView(null);
    } catch (cause) {
      setError(`Could not restore ${version.id}. ${describe(cause)}`);
    } finally {
      setRestoring(false);
    }
  };

  const about = (version: ImageVersion): string => {
    const prompt =
      version.run_id !== null ? runs.get(version.run_id)?.prompt : undefined;
    if (!prompt) {
      return methodLabel(version.method);
    }
    return prompt.length > PROMPT_SHOWN
      ? `${prompt.slice(0, PROMPT_SHOWN)}...`
      : prompt;
  };

  return (
    <section
      aria-label="Versions"
      className="shrink-0 border-t border-line bg-panel"
    >
      <header className="flex h-9 items-center gap-3 pr-2 pl-3 whitespace-nowrap">
        <h2 className="flex h-full">
          <button
            type="button"
            aria-expanded={open}
            onClick={() => onOpenChange(!open)}
            className="-ml-1 flex h-full cursor-default items-center gap-1 rounded-sm px-1 text-label focus-visible:focus-ring focus-visible:outline-none"
          >
            <Icon
              name="chevron"
              className={cn(
                "text-ink-muted transition-transform",
                !open && "-rotate-90",
              )}
            />
            Versions
          </button>
        </h2>
        <p className="flex min-w-0 flex-1 gap-3 overflow-hidden mono-annotation text-ink-muted">
          {facts(image, shown, runs, methods).map((fact, index) => (
            <span key={index} className={cn(index === 0 && "text-ink")}>
              {fact}
            </span>
          ))}
        </p>
        {isDrawing(image.name) && shown.width !== null && (
          <Export image={image} shown={shown} />
        )}
        {shown.file
          ? shown.version && (
              <span className="flex min-w-0 shrink-0 items-center gap-1.5 pr-1 text-label">
                <Icon name="check" />
                Saved as
                <span className="max-w-40 truncate mono-value">
                  {baseName(image.name)}
                </span>
              </span>
            )
          : shown.version && (
              <Tooltip
                content={`Put ${shown.version.id} back in ${baseName(image.name)}`}
                side="top"
              >
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={restoring}
                  onClick={() => shown.version && void restore(shown.version)}
                >
                  <Icon name="undo" />
                  Restore
                </Button>
              </Tooltip>
            )}
      </header>
      {error && <Notice className="mx-3 mb-2">{error}</Notice>}
      {open && (image.versions.length > 0 || pending > 0) && (
        <div className="flex gap-1.5 overflow-x-auto px-3 pb-2">
          {image.versions.map((version) => (
            <Tile
              key={version.id}
              label={version.id}
              picture={versionPicture(image, version, true)}
              shape={version}
              viewed={shown.version?.id === version.id}
              held={image.current === version.id}
              animated={version.frames > 1}
              about={about(version)}
              referring={{
                picked: referred.has(version.file),
                blocked: referred.has(version.file)
                  ? null
                  : versionBlock(image, version, edited),
                onToggle: () =>
                  toggleEntry(
                    image.name,
                    versionEntry(image, version),
                    Infinity,
                  ),
              }}
              onView={() => onView(version.id)}
            />
          ))}
          {loose && (
            <Tile
              label="file"
              picture={filePicture(image, true)}
              shape={image}
              viewed={shown.file}
              held
              animated={(image.frames ?? 1) > 1}
              about="Changed outside the app"
              onView={() => onView(null)}
            />
          )}
          {Array.from({ length: pending }, (_, index) => (
            <div
              key={index}
              className="flex shrink-0 flex-col items-center gap-0.75 border border-transparent px-0.75 pt-0.75 pb-0.5 text-ink-muted"
            >
              <span className="grid size-14 place-items-center rounded-sm border border-dashed border-line-control">
                <LoadingMark size={12} />
              </span>
              <span className="flex h-4 items-center mono-annotation">
                v{image.versions.length + index + 1}
              </span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
