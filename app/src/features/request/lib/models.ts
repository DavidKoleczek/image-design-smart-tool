import { listImageMethods } from "@/api/generation";
import type {
  ImageMethod,
  ImageMethods,
  ImageModelChoice,
  ImageProvider,
  ImageSetting,
} from "@/api/types";
import { describe } from "@/lib/errors";
import { methodLabel } from "@/lib/format";
import { createStore } from "@/lib/store";

type Read = { methods: ImageMethods | null; error: string | null };

const store = createStore<Read>({ methods: null, error: null });

/** Read what each way of making an image takes, and whether it is set up on the machine the server runs on. */
export async function loadMethods() {
  try {
    store.set({ methods: await listImageMethods(), error: null });
  } catch (cause) {
    store.update((current) => ({
      ...current,
      error: `Could not read what the image models take. ${describe(cause)}`,
    }));
  }
}

// Something set up since, such as a sign-in, shows once the app gets focus again.
window.addEventListener("focus", () => void loadMethods());

export function useMethods(): Read {
  return store.useValue();
}

/** The image providers, in the order they are offered. */
export const PROVIDERS: ImageProvider[] = ["openai", "chatgpt", "elevenlabs"];
/** What the image generation built into Codex is called, which chooses the image model itself. */
const CHATGPT_LABEL = "ChatGPT Images";
/** The extension of an animation. */
export const ANIMATION = ".gif";
/** What leaves a setting to the service, or to the tool. */
export const AUTO = "auto";

/** The image models a provider has; none for ChatGPT. */
export function modelsOf(
  provider: ImageProvider,
  methods: ImageMethods,
): { id: string; label: string }[] {
  return provider === "chatgpt" ? [] : methods[provider].models;
}

/** The image model picked at a provider: `model` when the provider has it, and its default otherwise. */
export function modelAt(
  provider: ImageProvider,
  model: string | null,
  methods: ImageMethods,
): ImageModelChoice {
  if (provider === "chatgpt") {
    return { provider, model: null };
  }
  const has = modelsOf(provider, methods).some((each) => each.id === model);
  return { provider, model: has ? model : methods[provider].default_model };
}

export function sameChoice(a: ImageModelChoice, b: ImageModelChoice): boolean {
  return a.provider === b.provider && a.model === b.model;
}

/** What an image model is called. */
export function imageModelLabel(
  { provider, model }: ImageModelChoice,
  methods: ImageMethods,
): string {
  return provider === "chatgpt"
    ? CHATGPT_LABEL
    : (modelsOf(provider, methods).find((each) => each.id === model)?.label ??
        model ??
        "");
}

/** What an image model is called with its provider, since several can have the same one: "Muse Image 2 (ElevenLabs)". */
export function choiceLabel(
  choice: ImageModelChoice,
  methods: ImageMethods,
): string {
  return `${imageModelLabel(choice, methods)} (${methodLabel(choice.provider)})`;
}

/** What made a version: the image model with its provider, or the method, and the model that ran it when it has one. */
export function madeBy(
  method: ImageMethod,
  model: string | null,
  methods: ImageMethods | null,
): string[] {
  if (methods !== null && method === "chatgpt") {
    return [choiceLabel({ provider: method, model: null }, methods)];
  }
  if (
    methods !== null &&
    model !== null &&
    (method === "openai" || method === "elevenlabs")
  ) {
    return [choiceLabel({ provider: method, model }, methods)];
  }
  return [methodLabel(method), ...(model ? [model] : [])];
}

/** What a request to an image model takes, whichever provider it is at. */
export type Takes = {
  /** The extensions the name of an image it makes can end in. */
  formats: string[];
  /** The values of each setting it takes. */
  settings: Partial<Record<ImageSetting, string[]>>;
  /** Whether it takes an exact width and height. */
  size: boolean;
  mask: boolean;
  compression: boolean;
  /** How many frames an animation can have; empty when it makes none. */
  frames: number[];
  /** The shortest and the longest a frame can show, in milliseconds. */
  frameMs: [number, number];
  /** The images a request can send. */
  maxImages: number;
  /** Whether marks go on a copy of the image, which counts among the images a request sends. */
  marksOnCopy: boolean;
};

export function takesOf(
  choice: ImageModelChoice,
  methods: ImageMethods,
): Takes {
  const { openai, chatgpt, elevenlabs } = methods;
  switch (choice.provider) {
    case "openai": {
      const [fewest, most] = openai.frames;
      return {
        formats: openai.formats,
        settings: {
          quality: openai.qualities,
          background: openai.backgrounds,
          complexity: openai.complexities,
        },
        size: true,
        mask: true,
        compression: true,
        frames: Array.from({ length: most - fewest + 1 }, (_, n) => fewest + n),
        frameMs: openai.frame_ms,
        maxImages: openai.max_images,
        marksOnCopy: false,
      };
    }
    case "chatgpt":
      return {
        formats: chatgpt.formats,
        settings: { background: [AUTO, "transparent"] },
        size: false,
        mask: false,
        compression: false,
        frames: [],
        frameMs: openai.frame_ms,
        maxImages: chatgpt.max_images,
        marksOnCopy: true,
      };
    case "elevenlabs": {
      const model = elevenlabs.models.find((each) => each.id === choice.model);
      return {
        formats: model?.formats ?? elevenlabs.formats,
        settings: model?.settings ?? {},
        size: model?.custom_size ?? false,
        mask: false,
        compression: false,
        frames: model?.frames ?? [],
        frameMs: elevenlabs.frame_ms,
        maxImages: model?.max_images ?? 1,
        marksOnCopy: true,
      };
    }
  }
}
