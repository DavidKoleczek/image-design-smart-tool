import type {
  AppImageRequest,
  ImageMethods,
  ImageRequest,
  SentMark,
  SentReference,
} from "@/api/types";
import { AUTO } from "@/features/request/lib/models";
import { sourceReference, type Target } from "@/features/request/lib/naming";
import type { Resolved } from "@/features/request/lib/resolve";

// In-progress images are asked for whenever the API sends them, so the image forms in the viewport.
const PREVIEWS = 2;

/** What guides a request besides its prompt, as the tools take it. */
export type SentGuide = {
  references: SentReference[];
  marks: SentMark[];
  /** The upload holding the mask; null for none. */
  mask: string | null;
};

/** The request as the library takes it. */
export function requestOf(
  target: Target,
  prompt: string,
  options: AppImageRequest,
  resolved: Resolved,
  methods: ImageMethods,
  guide: SentGuide,
): ImageRequest {
  const references = target.from
    ? [sourceReference(target.from), ...guide.references]
    : guide.references;
  const guides = {
    ...(references.length > 0 ? { references } : {}),
    ...(guide.marks.length > 0 ? { marks: guide.marks } : {}),
  };
  const name = target.image
    ? target.image.name
    : `${target.name}${resolved.format}`;
  // A version that is not what the image's file holds is edited by its id; the file itself, as it is.
  const version =
    target.image && !target.shown.file && target.shown.version
      ? { version: target.shown.version.id }
      : {};
  const frame =
    target.image && target.frame !== null ? { frame: target.frame } : {};
  const animation = {
    ...(resolved.frames !== null ? { frames: resolved.frames } : {}),
    ...(resolved.frameMs !== null ? { frame_ms: resolved.frameMs } : {}),
  };
  const picked = (value: string | null) => value !== null && value !== AUTO;
  if (resolved.model.provider === "elevenlabs") {
    const settings = {
      aspect_ratio: resolved.aspectRatio,
      resolution: resolved.resolution,
      quality: resolved.quality,
      background: resolved.background,
      thinking_level: resolved.thinkingLevel,
    };
    return {
      method: "elevenlabs",
      arguments: {
        prompt,
        name,
        ...version,
        ...frame,
        ...guides,
        model: resolved.model.model ?? "",
        ...(resolved.size ? { size: resolved.size } : {}),
        ...Object.fromEntries(
          Object.entries(settings).filter(([, value]) => picked(value)),
        ),
        ...animation,
      },
    };
  }
  if (resolved.model.provider === "chatgpt") {
    return {
      method: "chatgpt",
      arguments: {
        prompt,
        name,
        ...version,
        ...guides,
        transparent: resolved.background === "transparent",
        model: resolved.codexModel,
        reasoning_effort: resolved.reasoningEffort,
      },
    };
  }
  return {
    method: "openai",
    arguments: {
      prompt,
      name,
      ...version,
      ...frame,
      ...guides,
      ...(guide.mask !== null ? { mask: guide.mask } : {}),
      model: resolved.model.model ?? "",
      ...(resolved.size ? { size: resolved.size } : {}),
      quality: resolved.quality,
      ...(options.complexity ? { complexity: options.complexity } : {}),
      background: resolved.background,
      ...(resolved.compression !== null
        ? { compression: resolved.compression }
        : {}),
      ...animation,
      // The API sends none for an animation.
      previews:
        resolved.kind === "image"
          ? Math.min(PREVIEWS, methods.openai.max_previews)
          : 0,
    },
  };
}
