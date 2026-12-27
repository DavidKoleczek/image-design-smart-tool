import { useEffect, useState } from "react";

import { cancelImage, generateImage } from "@/api/generation";
import type {
  AppImageRequest,
  ImageListing,
  ImageMethods,
  ImageSummary,
} from "@/api/types";
import { flushAppState, updateAppState, useAppState } from "@/app/state";
import { Elapsed } from "@/components/Elapsed";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/field";
import { Icon } from "@/components/ui/icon";
import { LoadingMark } from "@/components/ui/loading-mark";
import { Notice } from "@/components/ui/notice";
import { Section } from "@/components/ui/section";
import { Tooltip } from "@/components/ui/tooltip";
import type { Runs } from "@/features/activity/lib/runs";
import {
  clearGuides,
  clearMask,
  setTool,
  uploadMask,
  useCanvas,
  useGuides,
  type CanvasMode,
} from "@/features/canvas/lib/canvas";
import { useSourceFrame } from "@/features/canvas/lib/frames";
import { sentMark } from "@/features/canvas/lib/marks";
import type { Shown } from "@/features/images/lib/viewed";
import { References } from "@/features/references/References";
import {
  addFiles,
  clearReferences,
  imageFiles,
  sentReferences,
  useReferences,
} from "@/features/references/lib/store";
import { ElevenLabsSignIn } from "@/features/request/ElevenLabs";
import { ImageModelRows } from "@/features/request/ImageModelPicker";
import { OutputOptions } from "@/features/request/OutputOptions";
import { PromptPicker } from "@/features/request/PromptPicker";
import { RequestPreview } from "@/features/request/RequestPreview";
import { RequestTargetHeader } from "@/features/request/RequestTargetHeader";
import { requestOf, type SentGuide } from "@/features/request/lib/build";
import {
  moveDraft,
  updateDraft,
  useDraft,
} from "@/features/request/lib/drafts";
import {
  folderIn,
  freeName,
  freeNewName,
  nameFrom,
  sendsSource,
  stem,
  typedName,
  type Source,
  type Target,
} from "@/features/request/lib/naming";
import { earlierPrompts } from "@/features/request/lib/prompts";
import {
  kindOf,
  makesNew,
  modelLabel,
  pickedModel,
  referenceRoom,
  resolve,
} from "@/features/request/lib/resolve";
import type { Sheet } from "@/features/request/lib/sheets";
import { problemOf } from "@/features/request/lib/validate";
import { describe, describeEnding } from "@/lib/errors";

// The runs seen working since the app opened. How one of them ended is said once it has; one that ended before the
// app opened is old news, which the image's status already tells.
const watched = new Set<string>();

function updateRequest(change: Partial<AppImageRequest>) {
  updateAppState((current) => ({
    ...current,
    request: { ...current.request, ...change },
  }));
}

/** The mask being painted on the canvas: how much of the image it covers, and the tools that paint it. */
function MaskSection({
  name,
  painted,
  open,
  onOpenChange,
}: {
  name: string;
  /** The share of the image the mask covers. */
  painted: number;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { tool } = useCanvas();
  return (
    <Section
      title="Mask"
      open={open}
      onOpenChange={onOpenChange}
      aside={
        <span className="pr-1 mono-annotation text-ink-muted">
          {painted > 0
            ? `${Math.max(1, Math.round(painted * 100))}% of the image`
            : "nothing painted"}
        </span>
      }
    >
      <div className="flex items-center gap-2">
        <Button
          variant="secondary"
          size="sm"
          aria-pressed={tool === "brush"}
          onClick={() => setTool("brush")}
          className="aria-pressed:border-accent-ink aria-pressed:bg-accent-soft"
        >
          <Icon name="area" />
          Paint
        </Button>
        <Button
          variant="secondary"
          size="sm"
          aria-pressed={tool === "eraser"}
          onClick={() => setTool("eraser")}
          className="aria-pressed:border-accent-ink aria-pressed:bg-accent-soft"
        >
          <Icon name="eraser" />
          Erase
        </Button>
        <span className="flex-1" />
        {painted > 0 && (
          <Button size="sm" onClick={() => clearMask(name)}>
            Clear
          </Button>
        )}
      </div>
    </Section>
  );
}

/** The request to an image model: what it is for, the prompt, what comes out, and Generate, or Stop while it works. */
export function ManualRequestForm({
  methods,
  listing,
  image,
  shown,
  runs,
  mode,
  newKey,
  onUseInNew,
  onCreated,
  onChanged,
  onView,
  sheet,
  onBack,
}: {
  methods: ImageMethods;
  listing: ImageListing | null;
  image: ImageSummary | null;
  shown: Shown | null;
  runs: Runs;
  mode: CanvasMode | null;
  newKey: string;
  onUseInNew: (name: string) => void;
  onCreated: (name: string) => Promise<void>;
  onChanged: () => Promise<void>;
  onView: (version: string | null) => void;
  /** What the form is open on, over the image's conversation. */
  sheet: Sheet;
  /** Go back to the conversation. */
  onBack: () => void;
}) {
  const { state } = useAppState();
  const options = state.request;
  const key = image ? image.name : newKey;
  const draft = useDraft(key);
  const references = useReferences(key);
  const guides = useGuides(key, shown?.picture?.key ?? null);
  const { numbered } = useCanvas();
  const frame = useSourceFrame(image, shown, mode);
  const [open, setOpen] = useState({
    prompt: true,
    mask: true,
    references: true,
    output: true,
  });
  const [starting, setStarting] = useState(false);
  const [stopping, setStopping] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [dismissed, setDismissed] = useState<string | null>(null);
  // While the request is previewed: the mask it would send, which is sent up before the library can say.
  const [previewing, setPreviewing] = useState<{
    mask: { upload: string; url: string } | null;
  } | null>(null);

  const model = pickedModel(options, methods);
  const kind = kindOf(image, draft.kind, options, model, methods);
  // A request that cannot change the image in view, or that makes another type of image, makes a new image from it,
  // which takes what a new image is picked.
  const crossing =
    image !== null && makesNew(image, "model", model, methods, kind);
  // An animation of one frame has no length of its own for an edit to keep.
  const long = shown !== null && shown.frames > 1;
  const resolved = resolve(options, methods, crossing ? null : image, kind, {
    size: draft.size,
    aspectRatio: draft.aspectRatio,
    resolution: draft.resolution,
    frames: draft.frames ?? (long ? null : options.frames),
    frameMs: draft.frameMs ?? (long ? null : options.frame_ms),
  });
  const folder = folderIn(listing, draft.folder);
  const typed = draft.name ?? freeNewName(listing, resolved.format, folder);
  // Nothing shows yet of an image whose first call has not made it, so there is no source to edit.
  const source: Source | null =
    image && shown && shown.picture !== null ? { image, shown, frame } : null;
  const unmade = image !== null && source === null;
  const target: Target = unmade
    ? { image: null, name: stem(image.name), from: null }
    : source
      ? crossing
        ? {
            image: null,
            name: freeName(
              listing,
              resolved.format,
              nameFrom(source, resolved.kind),
            ),
            from: source,
          }
        : source
      : {
          image: null,
          name: typedName(typed, folder),
          from: null,
        };
  // Only the guide of the mode the canvas is in goes out, since a request takes marks or a mask and not both.
  const marks = image && mode === "markup" ? guides.marks : [];
  const masked = image !== null && mode === "mask" && guides.painted > 0;
  const room = referenceRoom(resolved, sendsSource(target), marks.length > 0);
  const full =
    references.length >= room
      ? `${modelLabel(resolved, methods)} takes ${resolved.takes.maxImages} images`
      : null;
  const problem = problemOf(
    target,
    draft.prompt,
    resolved,
    methods,
    // The image the call makes is already listed, under the name the call gives it.
    unmade ? null : listing,
    references,
    room,
  );
  const run = image?.last_run ?? null;
  const running = image?.status === "running" && run !== null;
  const prompts = earlierPrompts(target, runs, listing);

  useEffect(() => {
    for (const each of listing?.images ?? []) {
      if (each.status === "running" && each.last_run) {
        watched.add(each.last_run.id);
      }
    }
  }, [listing]);

  const setPrompt = (prompt: string) => updateDraft(key, { prompt });

  /** The mask painted on the image in view, sent up for a request to take; null when the request has none. */
  const sendMask = async () =>
    masked && image && shown && shown.width !== null && shown.height !== null
      ? uploadMask(image.name, shown.width, shown.height)
      : null;

  const guide = (mask: string | null): SentGuide => ({
    references: sentReferences(references),
    marks: marks.map((mark) => sentMark(mark, numbered)),
    mask,
  });

  const generate = async () => {
    if (problem !== null || starting || running) {
      return;
    }
    setStarting(true);
    setFailure(null);
    try {
      // The server sends only references it knows the app offers, a pin among them once the pin is saved.
      await flushAppState();
      const mask = await sendMask();
      const request = requestOf(
        target,
        draft.prompt,
        options,
        resolved,
        methods,
        guide(mask?.upload ?? null),
      );
      const started = await generateImage(request);
      watched.add(started.run_id);
      if (unmade) {
        clearReferences(key);
        await onChanged();
        onBack();
      } else if (target.image) {
        // What guided the call went with it. The next message to the agent starts with nothing attached.
        clearGuides(target.image.name);
        clearReferences(key);
        // What the run makes lands in the image's file, so that is what shows while it works.
        onView(null);
        await onChanged();
        onBack();
      } else {
        // What the new image was made from says nothing about how it is changed next.
        clearReferences(key);
        moveDraft(key, started.name);
        await onCreated(started.name);
        onBack();
      }
    } catch (cause) {
      setFailure(`The request did not start. ${describe(cause)}`);
    } finally {
      setStarting(false);
    }
  };

  const preview = async () => {
    setFailure(null);
    try {
      await flushAppState();
      setPreviewing({ mask: await sendMask() });
    } catch (cause) {
      setFailure(`Could not preview the request. ${describe(cause)}`);
    }
  };

  const stop = async () => {
    if (!image || !run) {
      return;
    }
    setStopping(run.id);
    setFailure(null);
    try {
      await cancelImage(image.name);
    } catch (cause) {
      setStopping(null);
      setFailure(`Could not stop the request. ${describe(cause)}`);
    }
  };

  const ended =
    image && run && !running && watched.has(run.id) && dismissed !== run.id
      ? image.status
      : null;

  return (
    <div
      className="flex min-h-0 flex-1 flex-col"
      onKeyDown={(event) => {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
          event.preventDefault();
          void generate();
        }
      }}
      onPaste={(event) => {
        const files = imageFiles(event.clipboardData);
        if (files.length > 0) {
          event.preventDefault();
          addFiles(key, files, room);
        }
      }}
    >
      <header className="flex h-9 shrink-0 items-center gap-1.5 border-b border-line pr-3 pl-1.5">
        <Tooltip content="Back to the conversation" side="bottom">
          <Button
            size="sm"
            icon
            aria-label="Back to the conversation"
            onClick={onBack}
          >
            <Icon name="chevron" className="rotate-90" />
          </Button>
        </Tooltip>
        <h2 className="text-label">{sheet.title}</h2>
        <span className="flex-1" />
        <span className="truncate text-caption text-ink-muted">
          Sent as written, with no agent
        </span>
      </header>
      <div className="min-h-0 flex-1 overflow-y-auto">
        <RequestTargetHeader
          target={target}
          newKey={newKey}
          listing={listing}
          folder={folder}
          typed={typed}
          extension={resolved.format}
          onUseInNew={onUseInNew}
        >
          <ImageModelRows
            value={resolved.model}
            onProvider={(provider) => updateRequest({ provider })}
            onModel={(model) =>
              updateRequest({ provider: resolved.model.provider, model })
            }
            methods={methods}
          />
          <ElevenLabsSignIn wanted={resolved.model.provider === "elevenlabs"} />
        </RequestTargetHeader>
        <Section
          title="Prompt"
          open={open.prompt}
          onOpenChange={(prompt) => setOpen({ ...open, prompt })}
          aside={
            <PromptPicker
              editing={target.image !== null}
              prompts={prompts}
              current={draft.prompt}
              onPick={setPrompt}
            />
          }
        >
          <Textarea
            aria-label="Prompt"
            value={draft.prompt}
            onChange={(event) => setPrompt(event.target.value)}
            placeholder={
              image
                ? "Describe the change, like make the vase purple"
                : "Describe the image: subject, composition, style, and anything it must not have"
            }
            className="block field-sizing-content max-h-80 min-h-19 resize-none"
          />
        </Section>
        {image && mode === "mask" && (
          <MaskSection
            name={image.name}
            painted={guides.painted}
            open={open.mask}
            onOpenChange={(mask) => setOpen({ ...open, mask })}
          />
        )}
        <References
          open={open.references}
          onOpenChange={(shown) => setOpen({ ...open, references: shown })}
          target={key}
          references={references}
          room={room}
          full={full}
          first={
            (sendsSource(target) ? 2 : 1) +
            (resolved.takes.marksOnCopy && marks.length > 0 ? 1 : 0)
          }
          listing={listing}
          source={image?.name ?? null}
          edited={shown && !shown.file ? (shown.version?.id ?? null) : null}
          onError={setFailure}
        />
        <Section
          title="Output"
          open={open.output}
          onOpenChange={(output) => setOpen({ ...open, output })}
        >
          <OutputOptions
            options={options}
            resolved={resolved}
            methods={methods}
            target={target}
            onKind={(picked) =>
              image
                ? updateDraft(key, { kind: picked })
                : updateRequest({ kind: picked })
            }
          />
        </Section>
      </div>
      <footer className="shrink-0 border-t border-line bg-panel">
        {(failure ||
          ended === "failed" ||
          ended === "timed-out" ||
          ended === "cancelled" ||
          (problem && !problem.quiet && !running)) && (
          <div className="flex flex-col gap-2 px-3 pt-2.5">
            {failure && (
              <Notice onDismiss={() => setFailure(null)}>{failure}</Notice>
            )}
            {run &&
              (ended === "failed" ||
                ended === "timed-out" ||
                ended === "cancelled") && (
                <Notice
                  tone={ended === "cancelled" ? "neutral" : "danger"}
                  onDismiss={() => setDismissed(run.id)}
                >
                  {describeEnding(ended, run.error)}
                </Notice>
              )}
            {problem && !problem.quiet && !running && (
              <Notice tone="neutral" icon="warning" title={problem.title}>
                {problem.text}
              </Notice>
            )}
          </div>
        )}
        {running && run ? (
          <div className="mt-2.5 flex h-9 items-center gap-2 bg-accent-soft px-3">
            <LoadingMark size={12} />
            <span className="text-label">
              {stopping === run.id ? "Stopping" : "Working"}
            </span>
            <Elapsed since={run.started} />
            <span className="flex-1" />
            <Button
              variant="secondary"
              size="sm"
              disabled={stopping === run.id}
              onClick={() => void stop()}
            >
              <Icon name="stop" />
              Stop
            </Button>
          </div>
        ) : (
          <div className="flex gap-2 px-3 pt-2.5 pb-3">
            <Tooltip content="Preview request" side="top">
              <Button
                variant="secondary"
                size="lg"
                icon
                aria-label="Preview request"
                disabled={problem !== null}
                onClick={() => void preview()}
              >
                <Icon name="eye" />
              </Button>
            </Tooltip>
            <span
              title={problem?.title ?? problem?.text}
              className="flex min-w-0 flex-1"
            >
              <Button
                variant="primary"
                size="lg"
                className="flex-1"
                disabled={problem !== null || starting}
                onClick={() => void generate()}
              >
                {starting && <LoadingMark />}
                {starting ? "Starting" : "Generate"}
              </Button>
            </span>
          </div>
        )}
      </footer>
      <RequestPreview
        open={previewing !== null}
        request={
          previewing && problem === null
            ? requestOf(
                target,
                draft.prompt,
                options,
                resolved,
                methods,
                guide(previewing.mask?.upload ?? null),
              )
            : null
        }
        source={target.image ? target : null}
        from={target.from ?? null}
        references={references}
        marks={marks}
        marksNumbered={numbered}
        mask={previewing?.mask?.url ?? null}
        onClose={() => setPreviewing(null)}
        onGenerate={() => {
          setPreviewing(null);
          void generate();
        }}
      />
    </div>
  );
}
