import type { ImageSummary } from "@/api/types";
import { Elapsed } from "@/components/Elapsed";
import { Icon } from "@/components/ui/icon";
import { LoadingMark } from "@/components/ui/loading-mark";
import { fileGone } from "@/features/images/lib/images";
import { usePreview } from "@/features/images/lib/organize";
import { dimensions, failed } from "@/lib/format";
import { ago } from "@/lib/time";
import { cn } from "@/lib/utils";

// The detail columns, each showing once the pane is wide enough to leave the name room.
const COLUMNS = {
  size: "hidden w-20 shrink-0 text-right @[240px]:block",
  saved: "hidden w-8 shrink-0 text-right @[330px]:block",
  changed: "hidden w-26 shrink-0 text-right @[430px]:block",
};

/** Sticky column header for the details view of Your images. */
export function ImagesHeader() {
  return (
    <div
      role="none"
      className="sticky top-0 z-10 mb-0.5 flex h-6 items-center gap-2 border-b border-line bg-panel pr-2 pl-6.5 mono-annotation text-ink-muted"
    >
      <span className="min-w-10 flex-1 truncate">Name</span>
      <span className={COLUMNS.size}>Size</span>
      <span className={COLUMNS.saved}>Saved</span>
      <span className={COLUMNS.changed}>Changed</span>
    </div>
  );
}

/** How an image stands, when it is not as it should be: its last request failed, or its file is gone. */
export function Trouble({ image }: { image: ImageSummary }) {
  if (fileGone(image)) {
    return <Icon name="warning" label="File gone" className="text-danger" />;
  }
  return image.status !== null && failed(image.status) ? (
    <Icon name="warning" label="Failed" className="text-danger" />
  ) : null;
}

/** What follows an image's name in its line: how it stands, then its details as the pane widens. */
export function Details({ image }: { image: ImageSummary }) {
  return (
    <>
      <Trouble image={image} />
      {image.status === "running" && image.last_run ? (
        <span className="flex shrink-0 items-center gap-1.5">
          <LoadingMark />
          <Elapsed since={image.last_run.started} />
        </span>
      ) : (
        <span className="contents mono-annotation text-ink-muted">
          <span className={COLUMNS.size}>
            {image.width !== null &&
              image.height !== null &&
              dimensions(image.width, image.height)}
          </span>
          <span className={COLUMNS.saved}>{image.current}</span>
          <span className={COLUMNS.changed}>
            {image.modified && ago(image.modified)}
          </span>
        </span>
      )}
    </>
  );
}

/** A file on its way in, as the small copy made of it here, until the image it becomes is listed. */
export function Arriving({
  upload,
  className,
}: {
  upload: string;
  className?: string;
}) {
  const url = usePreview(upload);
  return (
    <span
      className={cn(
        "grid shrink-0 place-items-center overflow-hidden rounded-sm border border-line bg-field",
        className,
      )}
    >
      {url && (
        <img
          src={url}
          alt=""
          draggable={false}
          className="size-full object-cover opacity-60"
        />
      )}
    </span>
  );
}
