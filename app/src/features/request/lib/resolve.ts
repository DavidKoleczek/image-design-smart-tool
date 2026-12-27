import type {
  AppImageRequest,
  AppMethod,
  AppState,
  ImageMethods,
  ImageModelChoice,
  ImageSummary,
} from "@/api/types";
import type { CanvasMode } from "@/features/canvas/lib/canvas";
import type { Shown } from "@/features/images/lib/viewed";
import {
  ANIMATION,
  AUTO,
  choiceLabel,
  imageModelLabel,
  modelAt,
  PROVIDERS,
  takesOf,
  type Takes,
} from "@/features/request/lib/models";
import {
  DRAWING,
  extensionOf,
  isAnimation,
  isDrawing,
  STILL_FORMATS,
} from "@/features/request/lib/naming";

/** `AppImageRequest()` in schemas.py, for when the state cannot be read. */
export const DEFAULT_REQUEST: AppImageRequest = {
  provider: null,
  model: null,
  size: null,
  quality: "auto",
  format: ".png",
  background: "auto",
  kind: "image",
  frame_size: null,
  frames: 8,
  frame_ms: 200,
  complexity: null,
  compression: 100,
  aspect_ratio: null,
  resolution: null,
  thinking_level: null,
  codex_model: null,
  reasoning_effort: null,
};

/** The sizes offered besides the service's own choice. */
export const SIZES: { label: string; size: [number, number] }[] = [
  { label: "Square", size: [1024, 1024] },
  { label: "Landscape", size: [1536, 1024] },
  { label: "Portrait", size: [1024, 1536] },
];

/** The sizes offered for an animation, whose frames are smaller than a still image. */
export const FRAME_SIZES: { label: string; size: [number, number] }[] = [
  { label: "Square", size: [512, 512] },
  { label: "Landscape", size: [768, 512] },
  { label: "Portrait", size: [512, 768] },
];

// The formats with no transparency, and those that take a compression level.
const OPAQUE = [".jpg", ANIMATION];
const COMPRESSED = [".jpg", ".webp"];
const QUALITY_LABELS: Record<string, string> = { xhigh: "Extra high" };

/** What a request makes: a still image, or an animation. */
export type Kind = AppImageRequest["kind"];

/**
 * What a request to `model` makes: what the person `picked` for the image in view, and until they pick, what that
 * image is. A new image is what was picked last, where the model makes animations.
 */
export function kindOf(
  image: ImageSummary | null,
  picked: Kind | null,
  options: AppImageRequest,
  model: ImageModelChoice | null,
  methods: ImageMethods | null,
): Kind {
  if (model && methods && takesOf(model, methods).frames.length === 0) {
    return "image";
  }
  if (image === null) {
    return options.kind;
  }
  return picked ?? (isAnimation(image.name) ? "animation" : "image");
}

/**
 * Whether a request on `image` by `method` makes a new image from it rather than changing it, since the method cannot
 * change a file of its type, or the request makes another type: an image model on a drawing, or on an image of a format
 * it does not make, SVG on a raster, an animation of a still image, or a still image of one frame of an animation.
 */
export function makesNew(
  image: ImageSummary,
  method: AppMethod,
  model: ImageModelChoice | null,
  methods: ImageMethods,
  kind: Kind,
): boolean {
  if (method === "svg") {
    return !isDrawing(image.name);
  }
  return (
    isDrawing(image.name) ||
    (model !== null &&
      !takesOf(model, methods).formats.includes(extensionOf(image.name))) ||
    (kind === "animation") !== isAnimation(image.name)
  );
}

/**
 * Why the canvas cannot guide a request to `model` one way, with marks or with a mask; null when it can. `fresh` is
 * whether the request makes a new image from the one in view.
 */
export function guideBlock(
  kind: CanvasMode,
  image: ImageSummary | null,
  shown: Shown | null,
  model: ImageModelChoice | null,
  methods: ImageMethods | null,
  fresh: boolean,
): string | null {
  if (!image || !shown || shown.width === null) {
    return "Needs a source image";
  }
  if (fresh) {
    return kind === "mask"
      ? "A new image takes no mask"
      : "A new image takes no marks";
  }
  if (kind === "mask") {
    if (extensionOf(image.name) === DRAWING) {
      return "A drawing does not take a mask";
    }
    if (model && methods && !takesOf(model, methods).mask) {
      return `${choiceLabel(model, methods)} does not take a mask`;
    }
    if (shown.frames > 1) {
      return "An animation does not take a mask";
    }
  }
  return null;
}

/** What an image quality is called. */
export function qualityLabel(quality: string): string {
  return (
    QUALITY_LABELS[quality] ??
    quality.charAt(0).toUpperCase() + quality.slice(1)
  );
}

/** The image model a request goes to: the one picked last, at the provider picked last or the first set up. */
export function pickedModel(
  picked: { provider: AppImageRequest["provider"]; model: string | null },
  methods: ImageMethods,
): ImageModelChoice {
  const provider =
    picked.provider ??
    PROVIDERS.find((each) => methods[each].ready) ??
    PROVIDERS[0];
  return modelAt(provider, picked.model, methods);
}

/**
 * The image model the image's agent is given, as `design_image` picks it: the first of the person's order that fits
 * what was picked, is set up, and makes the image named, any image for a new one. A model the picked provider does not
 * have goes for none.
 */
export function designModel(
  picked: Pick<AppState["design"], "image_provider" | "image_model">,
  methods: ImageMethods,
  name: string | null,
): ImageModelChoice {
  const { design } = methods;
  const there = design.image_models.filter(
    ({ provider }) =>
      picked.image_provider === null || provider === picked.image_provider,
  );
  // ChatGPT's model is null too, which is not what picking none means.
  const wanted =
    picked.image_model === null
      ? []
      : there.filter(({ model }) => model === picked.image_model);
  const order = wanted.length > 0 ? wanted : there;
  const extension = name === null ? null : extensionOf(name);
  const ready = order.filter(({ provider }) => methods[provider].ready);
  const makes = ready.filter(
    (choice) =>
      extension === null ||
      !design.formats.includes(extension) ||
      takesOf(choice, methods).formats.includes(extension),
  );
  return makes[0] ?? ready[0] ?? order[0] ?? design.default_image_model;
}

/** What the picked options come to for this request: the options the model and the image's format do not take fall back. */
export type Resolved = {
  model: ImageModelChoice;
  takes: Takes;
  /** The extension the image's name ends in: the image's own on an edit. */
  format: string;
  kind: Kind;
  size: [number, number] | null;
  quality: string;
  background: string;
  /** Null for the tool's or the service's choice, and for a model that takes none. */
  aspectRatio: string | null;
  resolution: string | null;
  thinkingLevel: string | null;
  /**
   * For an animation, how many frames it has and how long each shows; null to keep those of the animation being
   * edited, and for a still image.
   */
  frames: number | null;
  frameMs: number | null;
  /** Null where the model or the format takes none. */
  compression: number | null;
  codexModel: string;
  reasoningEffort: string;
  /** Whether the format can have a transparent background. */
  transparency: boolean;
};

/** The number of frames nearest to `value` that an animation can have. */
export function nearestFrames(value: number, offered: number[]): number {
  return offered.reduce((near, each) =>
    Math.abs(each - value) < Math.abs(near - value) ? each : near,
  );
}

function same(a: [number, number] | null, b: [number, number] | null): boolean {
  return a !== null && b !== null && a[0] === b[0] && a[1] === b[1];
}

export function resolve(
  options: AppImageRequest,
  methods: ImageMethods,
  /** The image the request changes; null for a new image, also one made from the image in view. */
  image: ImageSummary | null,
  /** What a new image is: a still image, or an animation. An image being changed stays what it is. */
  kind: Kind,
  /** What was asked of an edit of `image`; a new image takes what was picked last. */
  edit: {
    size: [number, number] | null;
    aspectRatio: string | null;
    resolution: string | null;
    frames: number | null;
    frameMs: number | null;
  },
): Resolved {
  const model = pickedModel(options, methods);
  const takes = takesOf(model, methods);
  const stills = STILL_FORMATS.filter((format) =>
    takes.formats.includes(format),
  );
  const format = image
    ? extensionOf(image.name)
    : kind === "animation" && takes.frames.length > 0
      ? ANIMATION
      : stills.includes(options.format)
        ? options.format
        : stills[0];
  const animated = format === ANIMATION;
  const transparency = !OPAQUE.includes(format);
  const [shortest, longest] = takes.frameMs;
  const within = (value: number) =>
    Math.min(longest, Math.max(shortest, value));
  const { chatgpt } = methods;
  const codexModel =
    chatgpt.models.find((each) => each.id === options.codex_model) ??
    chatgpt.models.find((each) => each.id === chatgpt.default_model);
  const efforts = codexModel?.reasoning_efforts ?? [];
  // A value the model does not have, picked for another, is left to the service.
  const taken = (
    setting: keyof Takes["settings"],
    value: string | null,
  ): string | null =>
    value !== null && takes.settings[setting]?.includes(value) ? value : null;
  // At ElevenLabs an animation is sized by its shape alone.
  const sized = takes.size && !(animated && model.provider === "elevenlabs");
  const size = sized
    ? ((animated ? FRAME_SIZES : SIZES).find(({ size }) =>
        same(
          size,
          image ? edit.size : animated ? options.frame_size : options.size,
        ),
      )?.size ?? null)
    : null;
  return {
    model,
    takes,
    format,
    kind: animated ? "animation" : "image",
    size,
    quality: taken("quality", options.quality) ?? AUTO,
    background:
      options.background === "transparent" && !transparency
        ? AUTO
        : (taken("background", options.background) ?? AUTO),
    // An exact size takes the place of both.
    aspectRatio: size
      ? null
      : taken("aspect_ratio", image ? edit.aspectRatio : options.aspect_ratio),
    resolution:
      size || animated
        ? null
        : taken("resolution", image ? edit.resolution : options.resolution),
    thinkingLevel: taken("thinking_level", options.thinking_level),
    frames: !animated
      ? null
      : image
        ? edit.frames && nearestFrames(edit.frames, takes.frames)
        : nearestFrames(options.frames, takes.frames),
    frameMs: !animated
      ? null
      : image
        ? edit.frameMs && within(edit.frameMs)
        : within(options.frame_ms),
    compression:
      takes.compression && COMPRESSED.includes(format)
        ? options.compression
        : null,
    codexModel: codexModel?.id ?? chatgpt.default_model,
    reasoningEffort:
      options.reasoning_effort !== null &&
      efforts.includes(options.reasoning_effort)
        ? options.reasoning_effort
        : chatgpt.default_reasoning_effort,
    transparency,
  };
}

/** What the picked model is called. */
export function modelLabel(resolved: Resolved, methods: ImageMethods): string {
  return imageModelLabel(resolved.model, methods);
}

/**
 * How many references the request can take: the images the model takes, less the image being edited and, where the
 * marks go on a copy of it, that copy.
 */
export function referenceRoom(
  { takes }: Resolved,
  editing: boolean,
  marked: boolean,
): number {
  const taken = (editing ? 1 : 0) + (takes.marksOnCopy && marked ? 1 : 0);
  return Math.max(0, takes.maxImages - taken);
}
