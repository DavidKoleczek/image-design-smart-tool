import type {
  AppDesignRequest,
  ImageMethods,
  ImageModelChoice,
  ImageSetting,
} from "@/lib/api";
import { updateDraft } from "@/lib/drafts";
import { AUTO, takesOf } from "@/lib/models";
import { addEntries, clearReferences, entryOf } from "@/lib/references";
import { FRAME_SIZES, SIZES } from "@/lib/request";
import { updateAppState } from "@/lib/state";
import type { ImageCall } from "@/lib/thread";

/** What the person picked for the agent to pass to its image calls; null for each thing left to the agent. */
export type ImagePicks = Pick<AppDesignRequest, "size" | ImageSetting>;

export const NO_PICKS: ImagePicks = {
  size: null,
  aspect_ratio: null,
  resolution: null,
  quality: null,
  complexity: null,
  background: null,
  thinking_level: null,
};

/** What each setting is called, in the order they are offered. */
export const SETTING_LABELS: Record<ImageSetting, string> = {
  aspect_ratio: "Aspect ratio",
  resolution: "Resolution",
  quality: "Quality",
  complexity: "Complexity",
  background: "Background",
  thinking_level: "Thinking",
};

/** What there is to pick for the agent's calls to an image model; nothing the model does not take is in it. */
export type Offered = {
  /** Empty for a model that takes no exact size. */
  sizes: typeof SIZES;
  /** Each setting it takes with its values, in the order they are offered. */
  settings: [ImageSetting, string[]][];
};

export function offeredBy(
  model: ImageModelChoice,
  methods: ImageMethods,
  animated: boolean,
): Offered {
  const takes = takesOf(model, methods);
  // ElevenLabs sizes an animation by its aspect ratio alone.
  const shapeOnly = animated && model.provider === "elevenlabs";
  const names = Object.keys(SETTING_LABELS) as ImageSetting[];
  return {
    sizes: !takes.size || shapeOnly ? [] : animated ? FRAME_SIZES : SIZES,
    settings: names.flatMap((name): Offered["settings"] => {
      const values = takes.settings[name]?.filter((value) => value !== AUTO);
      return values && !(shapeOnly && name === "resolution")
        ? [[name, values]]
        : [];
    }),
  };
}

/** What of `picks` is offered. An exact size takes the place of an aspect ratio and a resolution. */
export function takenOf(picks: ImagePicks, offered: Offered): ImagePicks {
  const wanted = picks.size?.join("x");
  const size =
    offered.sizes.find((each) => each.size.join("x") === wanted)?.size ?? null;
  const taken: ImagePicks = { ...NO_PICKS, size };
  for (const [name, values] of offered.settings) {
    const value = picks[name];
    if (value && values.includes(value)) {
      taken[name] = value;
    }
  }
  return size ? { ...taken, aspect_ratio: null, resolution: null } : taken;
}

function pair(value: string | undefined): [number, number] | null {
  const [width, height] = (value ?? "").split("x").map(Number);
  return Number.isInteger(width) && Number.isInteger(height)
    ? [width, height]
    : null;
}

/**
 * Fill the request being written by hand for `key` from an image call, so the editor opens on what the call sends:
 * its prompt, its references, and the model and output options it set.
 */
export function fillEditor(
  key: string,
  call: ImageCall,
  methods: ImageMethods,
) {
  const set = new Map(call.parameters);
  const { provider, model } = call;
  const { settings } = takesOf({ provider, model }, methods);
  const taken = (name: keyof typeof settings) => {
    const value = set.get(name) ?? null;
    return value !== null && settings[name]?.includes(value) ? value : null;
  };
  const shape = {
    aspectRatio: taken("aspect_ratio"),
    resolution: taken("resolution"),
  };
  updateDraft(key, {
    prompt: call.prompt,
    ...(call.edits ? { size: pair(set.get("size")), ...shape } : {}),
  });
  clearReferences(key);
  addEntries(
    key,
    call.images
      .filter((image) => image.role === "reference")
      .map((image) => entryOf(image.path)),
    Infinity,
  );
  updateAppState((current) => ({
    ...current,
    request: {
      ...current.request,
      provider,
      model,
      quality: taken("quality") ?? AUTO,
      complexity: taken("complexity"),
      background: set.get("transparent")
        ? "transparent"
        : (taken("background") ?? AUTO),
      thinking_level: taken("thinking_level"),
      ...(call.edits
        ? {}
        : { aspect_ratio: shape.aspectRatio, resolution: shape.resolution }),
    },
  }));
}
