import type {
  AppImageRequest,
  ImageListing,
  ImageSummary,
  SentReference,
} from "@/api/types";
import { framePicture, type Picture } from "@/features/images/lib/pictures";
import type { Shown } from "@/features/images/lib/viewed";
import { ANIMATION } from "@/features/request/lib/models";
import { baseName, joined } from "@/lib/paths";

const NEW_NAME = "new-image";
/** The extension of a drawing, which only the SVG method makes and changes. */
export const DRAWING = ".svg";
/** The formats of a still image, whether or not the picked image model makes them. */
export const STILL_FORMATS = [".png", ".jpg", ".webp"];

/** A name's extension, lowercased, with its dot. */
export function extensionOf(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot < 0 ? "" : name.slice(dot).toLowerCase();
}

export function isDrawing(name: string): boolean {
  return extensionOf(name) === DRAWING;
}

export function isAnimation(name: string): boolean {
  return extensionOf(name) === ANIMATION;
}

/**
 * A name no image in the directory has, without its extension: `wanted`, then `wanted-2`, and so on. By default
 * `new-image`, for a new image.
 */
export function freeName(
  listing: ImageListing | null,
  format: string,
  wanted: string = NEW_NAME,
): string {
  const taken = new Set(
    (listing?.images ?? []).map((image) => image.name.toLowerCase()),
  );
  for (let count = 1; ; count += 1) {
    const name = count === 1 ? wanted : `${wanted}-${count}`;
    if (!taken.has(`${name}${format}`.toLowerCase())) {
      return name;
    }
  }
}

/** A name for a new image in `folder` that no image there has, without the folder or the extension. */
export function freeNewName(
  listing: ImageListing | null,
  format: string,
  folder: string,
): string {
  return baseName(freeName(listing, format, joined(folder, NEW_NAME)));
}

/** The folder a new image goes in: the one picked, while the directory has it, and otherwise the top. */
export function folderIn(listing: ImageListing | null, picked: string): string {
  return listing?.folders.includes(picked) ? picked : "";
}

/** An image's name without its extension, in its folder. */
export function stem(name: string): string {
  const extension = extensionOf(name);
  return extension ? name.slice(0, -extension.length) : name;
}

/** A new image's name in `folder` as typed, before the extension its format sets; "" while none is typed. */
export function typedName(typed: string, folder: string): string {
  const name = typed.trim().replaceAll("\\", "/");
  return name && joined(folder, name);
}

/**
 * An image in view, and what of it shows. Of an animation a request sends one `frame`, which is null for anything
 * else.
 */
export type Source = {
  image: ImageSummary;
  shown: Shown;
  frame: number | null;
};

/**
 * What the request is for: an image in view, or a new image and the name it will have without its extension. A new
 * image made `from` the image in view has it as its first reference.
 */
export type Target =
  | (Source & { from?: undefined })
  | { image: null; name: string; from: Source | null };

/** The file of what shows of an image: the version in view, or the image's file. */
export function sourcePath(source: Source): string {
  return source.shown.version && !source.shown.file
    ? source.shown.version.file
    : source.image.path;
}

/** What a request sends of an image in view, to show: the frame it sends of an animation, or what shows of it. */
export function sourcePicture(source: Source, small = false): Picture | null {
  const picture = source.shown.picture;
  if (picture === null) {
    return null;
  }
  return source.frame === null
    ? { ...picture, small }
    : framePicture(picture, source.frame, small);
}

/** The name, without its extension, of a new image made from an image in view: a still of one frame says which. */
export function nameFrom(
  source: Source,
  kind: AppImageRequest["kind"] | null,
): string {
  const name = stem(source.image.name);
  return source.frame !== null && kind === "image"
    ? `${name}-frame-${source.frame + 1}`
    : name;
}

/** The image a new one is made from, as the first of the references it is sent with. */
export function sourceReference(source: Source): SentReference {
  return {
    path: sourcePath(source),
    ...(source.frame !== null ? { frame: source.frame } : {}),
  };
}

/** Whether the request sends an image in view, as the image it edits or as the one a new image is made from. */
export function sendsSource(target: Target): boolean {
  return target.image !== null || target.from !== null;
}
