import type { ReactNode } from "react";

import type { ImageListing } from "@/api/types";
import { Thumb } from "@/components/Thumb";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@/components/ui/menu";
import { NewImageName } from "@/features/request/NewImageName";
import {
  sourcePicture,
  type Source,
  type Target,
} from "@/features/request/lib/naming";
import { dimensions } from "@/lib/format";

/**
 * What a request is for: the image in view, a new one made from it, or a new image and its name, over whatever rows
 * configure the request.
 */
export function RequestTargetHeader({
  target,
  newKey,
  listing,
  folder,
  typed,
  extension,
  onUseInNew,
  children,
}: {
  target: Target;
  /** What a new image's request is kept under. */
  newKey: string;
  listing: ImageListing | null;
  /** The folder a new image goes in, "" for the top. */
  folder: string;
  /** A new image's name as it stands in the field. */
  typed: string;
  extension: string;
  onUseInNew: (name: string) => void;
  children?: ReactNode;
}) {
  const source: Source | null = target.image ? target : target.from;
  return (
    <div className="flex shrink-0 flex-col gap-2 border-b border-line p-3">
      <div className="flex items-center gap-2.5">
        {source ? (
          <>
            <Thumb
              picture={sourcePicture(source, true)}
              shape={source.shown}
              className="size-11"
            />
            <div className="flex min-w-0 flex-1 flex-col gap-0.5">
              <span className="truncate mono-value">{source.image.name}</span>
              {target.image ? (
                <span className="flex gap-2 mono-annotation text-ink-muted">
                  {source.shown.version && (
                    <span>{source.shown.version.id}</span>
                  )}
                  {source.shown.width !== null &&
                    source.shown.height !== null && (
                      <span>
                        {dimensions(source.shown.width, source.shown.height)}
                      </span>
                    )}
                  {source.frame !== null && (
                    <span>frame {source.frame + 1}</span>
                  )}
                </span>
              ) : (
                <span className="flex min-w-0 gap-1.5 text-caption text-ink-muted">
                  Makes
                  <span className="truncate mono-value text-ink">
                    {target.name}
                    {extension}
                  </span>
                </span>
              )}
            </div>
            <Menu>
              <MenuTrigger
                render={
                  <Button size="sm" icon aria-label="More for the source" />
                }
              >
                <Icon name="more" />
              </MenuTrigger>
              <MenuContent align="end">
                <MenuItem onClick={() => onUseInNew(source.image.name)}>
                  <Icon name="image" />
                  Use as a reference instead
                </MenuItem>
              </MenuContent>
            </Menu>
          </>
        ) : (
          <NewImageName
            draftKey={newKey}
            listing={listing}
            folder={folder}
            typed={typed}
            extension={extension}
          />
        )}
      </div>
      {children}
    </div>
  );
}
