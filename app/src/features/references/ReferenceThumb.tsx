import { useEffect, useRef, useState } from "react";

import { Icon } from "@/components/ui/icon";
import { useThumb } from "@/features/references/lib/thumbs";
import { cn } from "@/lib/utils";

/**
 * A small preview of a reference: the copy made here for an upload, or the server's for a file it offers. The
 * server's is read once the preview first comes into view, so a folder of hundreds asks only for those scrolled to.
 * It crops the image to its own shape, unless `whole`, for a square preview large enough to show a wide image whole.
 */
export function ReferenceThumb({
  reference,
  whole = false,
  className,
}: {
  reference: { path: string | null; thumb?: string | null };
  whole?: boolean;
  className?: string;
}) {
  const box = useRef<HTMLSpanElement>(null);
  const [seen, setSeen] = useState(false);
  const [tall, setTall] = useState(false);
  useEffect(() => {
    const element = box.current;
    if (seen || !element) {
      return;
    }
    const watcher = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        setSeen(true);
      }
    });
    watcher.observe(element);
    return () => watcher.disconnect();
  }, [seen]);
  const read = useThumb(reference.thumb || !seen ? null : reference.path);
  const url = reference.thumb ?? read.url;
  return (
    <span
      ref={box}
      className={cn(
        "relative grid shrink-0 grid-rows-1 place-items-center overflow-hidden rounded-sm border border-line bg-field text-ink-faint",
        className,
      )}
    >
      {url ? (
        <img
          src={url}
          alt=""
          draggable={false}
          onLoad={({ currentTarget: { naturalWidth, naturalHeight } }) =>
            setTall(naturalHeight > naturalWidth)
          }
          // The checkerboard is the image's own, so it shows through the image and not around it.
          className={cn(
            "block checker",
            !whole ? "size-full object-cover" : tall ? "h-full" : "w-full",
          )}
        />
      ) : (
        read.error && <Icon name="warning" />
      )}
    </span>
  );
}
