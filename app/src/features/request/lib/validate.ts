import type { ImageListing, ImageMethods } from "@/api/types";
import type { Reference } from "@/features/references/lib/store";
import type { Target } from "@/features/request/lib/naming";
import { modelLabel, type Resolved } from "@/features/request/lib/resolve";
import { methodLabel } from "@/lib/format";
import { typedProblem } from "@/lib/paths";

/** Why a request cannot be sent. A `quiet` one is plain from the form itself, so only the Generate button says it. */
export type Problem = {
  /** What it is in a few words, when `text` is the library's own account of what to set up. */
  title?: string;
  text: string;
  quiet: boolean;
};

/** Validate the name of a new image or drawing against path rules and existing images. */
export function validateNewImageName(
  name: string,
  extension: string,
  listing: ImageListing | null,
  options?: { checkTyped?: boolean; emptyText?: string },
): Problem | null {
  if (name === "") {
    return {
      text: options?.emptyText ?? "Give the image a name.",
      quiet: true,
    };
  }
  if (options?.checkTyped !== false) {
    const typed = typedProblem(name, extension);
    if (typed) {
      return { text: typed, quiet: false };
    }
  }
  const wanted = `${name}${extension}`.toLowerCase();
  if (listing?.images.some((image) => image.name.toLowerCase() === wanted)) {
    return { text: "Another image already has that name.", quiet: false };
  }
  return null;
}

/** Validate references attached to a request: failed uploads, optional room limit, and in-flight uploads. */
export function validateReferences(
  references: Pick<Reference, "name" | "state">[],
  limit?: { room: number; overMessage: string },
): Problem | null {
  const failed = references.find((reference) => reference.state === "failed");
  if (failed) {
    return {
      text: `${failed.name} did not reach the app. Remove it and add it again.`,
      quiet: false,
    };
  }
  if (limit && references.length > limit.room) {
    return { text: limit.overMessage, quiet: false };
  }
  if (references.some((reference) => reference.state === "uploading")) {
    return { text: "A reference is still being added.", quiet: true };
  }
  return null;
}

/**
 * Why the request cannot be sent as it stands, for the person; null when it can. The library checks every request
 * again, so this only covers what the form can say sooner and in the app's terms.
 */
export function problemOf(
  target: Target,
  prompt: string,
  resolved: Resolved,
  methods: ImageMethods,
  listing: ImageListing | null,
  references: Reference[],
  /** How many references the request can take. */
  room: number,
): Problem | null {
  const { provider } = resolved.model;
  const method = methods[provider];
  if (!method.ready) {
    return {
      title: `${methodLabel(provider)} is not set up where the app runs.`,
      text: method.problem ?? "",
      quiet: false,
    };
  }
  if (!target.image) {
    const nameProblem = validateNewImageName(
      target.name,
      resolved.format,
      listing,
      { checkTyped: target.from === null },
    );
    if (nameProblem) {
      return nameProblem;
    }
  }
  const referenceProblem = validateReferences(references, {
    room,
    overMessage: `${modelLabel(resolved, methods)} takes ${resolved.takes.maxImages} images in a request, counting the image being edited${resolved.takes.marksOnCopy ? " and its marked copy" : ""}. Remove a reference.`,
  });
  if (referenceProblem) {
    return referenceProblem;
  }
  return prompt.trim() === "" ? { text: "Write a prompt.", quiet: true } : null;
}
