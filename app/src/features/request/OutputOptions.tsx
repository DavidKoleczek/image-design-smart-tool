import type { AppImageRequest, ImageMethods } from "@/api/types";
import { updateSettings, useSettings } from "@/app/settings";
import { updateAppState } from "@/app/state";
import { FormRow } from "@/components/ui/form-row";
import { Icon } from "@/components/ui/icon";
import { Segmented } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { ValueField } from "@/components/ui/value-field";
import { useDurations } from "@/features/canvas/lib/frames";
import { updateDraft } from "@/features/request/lib/drafts";
import { effortLabel } from "@/features/request/lib/drawing";
import { AUTO } from "@/features/request/lib/models";
import { STILL_FORMATS, type Target } from "@/features/request/lib/naming";
import {
  FRAME_SIZES,
  nearestFrames,
  qualityLabel,
  SIZES,
  type Kind,
  type Resolved,
} from "@/features/request/lib/resolve";
import { dimensions } from "@/lib/format";
import { cn } from "@/lib/utils";

const KEEPS_FORMAT = "An edit keeps the image's format";
const NO_TRANSPARENCY = "JPEG has no transparency";
const AS_GIF = "An animation is saved as a GIF";
const OPAQUE_ANIMATION = "An animation has no transparent background";
const BY_SIZE = "Set by the size";

const FORMATS: Record<string, string> = {
  ".png": "PNG",
  ".jpg": "JPEG",
  ".webp": "WebP",
};
// The order the backgrounds read in: the service's choice, then the two it can be told.
const BACKGROUNDS = [AUTO, "opaque", "transparent"];

function updateRequest(change: Partial<AppImageRequest>) {
  updateAppState((current) => ({
    ...current,
    request: { ...current.request, ...change },
  }));
}

/**
 * What the image comes out as. Only what the picked model takes shows, and an option the image's format or an animation
 * does not take is greyed out.
 */
export function OutputOptions({
  options,
  resolved,
  methods,
  target,
  onKind,
}: {
  options: AppImageRequest;
  resolved: Resolved;
  methods: ImageMethods;
  target: Target;
  /** Pick what the request makes: a still image, or an animation. */
  onKind: (kind: Kind) => void;
}) {
  const { advanced } = useSettings().settings;
  const { chatgpt } = methods;
  const { takes, model } = resolved;
  const formats = STILL_FORMATS.filter((format) =>
    takes.formats.includes(format),
  );
  const backgrounds = BACKGROUNDS.filter(
    (background) =>
      background === AUTO || takes.settings.background?.includes(background),
  );
  const { complexity: complexities, quality: qualities } = takes.settings;
  const more =
    complexities !== undefined ||
    takes.compression ||
    model.provider === "chatgpt";
  const source = target.image ? target.shown : null;
  const animated = resolved.kind === "animation";
  const sizes = animated ? FRAME_SIZES : SIZES;
  const size = resolved.size ? resolved.size.join("x") : AUTO;
  // An animation being edited keeps its own length until another is set, so that is what the fields start on.
  const kept = animated && source !== null && source.frames > 1;
  const durations = useDurations(source?.picture ?? null, kept);
  const [shortest, longest] = takes.frameMs;
  const frames =
    resolved.frames ??
    (animated
      ? nearestFrames(kept ? source.frames : options.frames, takes.frames)
      : 0);
  const frameMs =
    resolved.frameMs ??
    Math.min(longest, Math.max(shortest, durations?.[0] ?? options.frame_ms));
  const setFrames = (frames: number) =>
    target.image
      ? updateDraft(target.image.name, { frames })
      : updateRequest({ frames });
  const [fewest, most] = [takes.frames[0], takes.frames.at(-1) ?? 0];
  // An animation at ElevenLabs is sized by its shape alone.
  const sized = takes.size && !(animated && model.provider === "elevenlabs");
  const shape = (change: { aspectRatio?: string; resolution?: string }) => {
    const picked = (value: string) => (value === AUTO ? null : value);
    if (target.image) {
      updateDraft(target.image.name, {
        ...(change.aspectRatio
          ? { aspectRatio: picked(change.aspectRatio) }
          : {}),
        ...(change.resolution ? { resolution: picked(change.resolution) } : {}),
      });
    } else {
      updateRequest({
        ...(change.aspectRatio
          ? { aspect_ratio: picked(change.aspectRatio) }
          : {}),
        ...(change.resolution ? { resolution: picked(change.resolution) } : {}),
      });
    }
  };
  const bySize = resolved.size ? BY_SIZE : undefined;
  const asSource = target.image ? "Match source" : "Auto";
  const codexModel = chatgpt.models.find(
    (model) => model.id === resolved.codexModel,
  );
  return (
    <div className="flex flex-col gap-2">
      {takes.frames.length > 0 && (
        <FormRow label="Type">
          <Segmented<Kind>
            label="Type"
            size="sm"
            full
            className="flex-1"
            value={resolved.kind}
            onChange={onKind}
            options={[
              { value: "image", label: "Image" },
              { value: "animation", label: "Animation" },
            ]}
          />
        </FormRow>
      )}
      {sized && (
        <FormRow label={animated ? "Frame size" : "Size"}>
          <Select
            label={animated ? "Frame size" : "Size"}
            value={size}
            onChange={(picked) => {
              const size =
                sizes.find((each) => each.size.join("x") === picked)?.size ??
                null;
              if (target.image) {
                updateDraft(target.image.name, { size });
              } else {
                updateRequest(animated ? { frame_size: size } : { size });
              }
            }}
            items={[
              {
                value: AUTO,
                label: asSource,
                aside:
                  source && source.width !== null && source.height !== null
                    ? dimensions(source.width, source.height)
                    : undefined,
              },
              ...sizes.map((each) => ({
                value: each.size.join("x"),
                label: each.label,
                aside: dimensions(...each.size),
              })),
            ]}
          />
        </FormRow>
      )}
      {takes.settings.aspect_ratio && (
        <FormRow label="Aspect ratio" off={bySize}>
          <Select
            label="Aspect ratio"
            value={resolved.aspectRatio ?? AUTO}
            disabled={bySize !== undefined}
            onChange={(aspectRatio) => shape({ aspectRatio })}
            items={takes.settings.aspect_ratio.map((ratio) => ({
              value: ratio,
              label: ratio === AUTO ? asSource : ratio,
            }))}
          />
        </FormRow>
      )}
      {takes.settings.resolution && !animated && (
        <FormRow label="Resolution" off={bySize}>
          <Select
            label="Resolution"
            value={resolved.resolution ?? AUTO}
            disabled={bySize !== undefined}
            onChange={(resolution) => shape({ resolution })}
            items={[
              { value: AUTO, label: asSource },
              ...takes.settings.resolution.map((resolution) => ({
                value: resolution,
                label: resolution,
              })),
            ]}
          />
        </FormRow>
      )}
      {animated && (
        <>
          <FormRow label="Frames">
            {most - fewest + 1 === takes.frames.length ? (
              <ValueField
                label="Count"
                className="flex-1"
                value={frames}
                min={fewest}
                max={most}
                onChange={setFrames}
              />
            ) : (
              <Select
                label="Frames"
                value={String(frames)}
                onChange={(picked) => setFrames(Number(picked))}
                items={takes.frames.map((count) => ({
                  value: String(count),
                  label: String(count),
                }))}
              />
            )}
          </FormRow>
          <FormRow label="Frame time">
            <ValueField
              label="Each"
              className="flex-1"
              value={frameMs}
              min={shortest}
              max={longest}
              step={10}
              unit="ms"
              onChange={(frameMs) =>
                target.image
                  ? updateDraft(target.image.name, { frameMs })
                  : updateRequest({ frame_ms: frameMs })
              }
            />
          </FormRow>
        </>
      )}
      {qualities && (
        <FormRow label="Quality">
          <Select
            label="Quality"
            value={resolved.quality}
            onChange={(quality) => updateRequest({ quality })}
            items={[
              { value: AUTO, label: qualityLabel(AUTO) },
              ...qualities
                .filter((quality) => quality !== AUTO)
                .map((quality) => ({
                  value: quality,
                  label: qualityLabel(quality),
                })),
            ]}
          />
        </FormRow>
      )}
      {formats.length > 1 && (
        <FormRow label="Format">
          <Segmented
            label="Format"
            size="sm"
            full
            className="flex-1"
            value={resolved.format in FORMATS ? resolved.format : null}
            onChange={(format) => updateRequest({ format })}
            options={formats.map((format) => ({
              value: format,
              label: FORMATS[format] ?? format.slice(1).toUpperCase(),
              disabled: animated
                ? AS_GIF
                : target.image
                  ? KEEPS_FORMAT
                  : format === ".jpg" && options.background === "transparent"
                    ? NO_TRANSPARENCY
                    : undefined,
            }))}
          />
        </FormRow>
      )}
      {backgrounds.length > 1 && (
        <FormRow label="Background">
          <Segmented
            label="Background"
            size="sm"
            full
            className="flex-1"
            value={resolved.background}
            onChange={(background) =>
              updateRequest({
                background,
                // A new image asked to be transparent moves to a format that can be.
                ...(background === "transparent" &&
                !target.image &&
                options.format === ".jpg"
                  ? { format: ".png" }
                  : {}),
              })
            }
            options={backgrounds.map((background) => ({
              value: background,
              label: qualityLabel(background),
              disabled:
                background === "transparent" && animated
                  ? OPAQUE_ANIMATION
                  : background === "transparent" &&
                      target.image &&
                      !resolved.transparency
                    ? NO_TRANSPARENCY
                    : undefined,
            }))}
          />
        </FormRow>
      )}
      {takes.settings.thinking_level && (
        <FormRow label="Thinking">
          <Segmented
            label="Thinking"
            size="sm"
            full
            className="flex-1"
            value={resolved.thinkingLevel ?? AUTO}
            onChange={(level) =>
              updateRequest({ thinking_level: level === AUTO ? null : level })
            }
            options={[AUTO, ...takes.settings.thinking_level].map((level) => ({
              value: level,
              label: qualityLabel(level),
            }))}
          />
        </FormRow>
      )}
      {more && (
        <button
          type="button"
          aria-expanded={advanced}
          onClick={() =>
            updateSettings((current) => ({
              ...current,
              advanced: !current.advanced,
            }))
          }
          className="-ml-1 flex h-6 cursor-default items-center gap-1 self-start rounded-sm pr-1.5 pl-0.5 text-label text-ink-muted hover:bg-hover hover:text-ink focus-visible:focus-ring focus-visible:outline-none"
        >
          <Icon
            name="chevron"
            className={cn("transition-transform", !advanced && "-rotate-90")}
          />
          Advanced
        </button>
      )}
      {more && advanced && (
        <>
          {complexities && (
            <FormRow label="Complexity">
              <Segmented
                label="Complexity"
                size="sm"
                full
                className="flex-1"
                value={options.complexity ?? AUTO}
                onChange={(complexity) =>
                  updateRequest({
                    complexity: complexity === AUTO ? null : complexity,
                  })
                }
                options={[AUTO, ...complexities].map((complexity) => ({
                  value: complexity,
                  label: qualityLabel(complexity),
                }))}
              />
            </FormRow>
          )}
          {takes.compression && (
            <FormRow
              label="Compression"
              off={
                resolved.compression === null ? "For a JPEG or WebP" : undefined
              }
            >
              <ValueField
                label="Level"
                className="flex-1"
                value={options.compression}
                min={0}
                max={100}
                unit="%"
                disabled={resolved.compression === null}
                onChange={(compression) => updateRequest({ compression })}
              />
            </FormRow>
          )}
          {model.provider === "chatgpt" && (
            <>
              <FormRow label="Codex model">
                <Select
                  label="Codex model"
                  value={resolved.codexModel}
                  onChange={(codex_model) => updateRequest({ codex_model })}
                  items={chatgpt.models.map((model) => ({
                    value: model.id,
                    label: model.label,
                  }))}
                />
              </FormRow>
              <FormRow label="Reasoning">
                <Select
                  label="Reasoning effort"
                  value={resolved.reasoningEffort}
                  onChange={(reasoning_effort) =>
                    updateRequest({ reasoning_effort })
                  }
                  items={(
                    codexModel?.reasoning_efforts ?? [resolved.reasoningEffort]
                  ).map((effort) => ({
                    value: effort,
                    label: effortLabel(effort),
                  }))}
                />
              </FormRow>
            </>
          )}
        </>
      )}
    </div>
  );
}
