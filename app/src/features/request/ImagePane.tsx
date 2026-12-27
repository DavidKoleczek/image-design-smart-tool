import { useMemo, useState } from "react";

import { cancelImage, designImage, steerImage } from "@/api/generation";
import type {
  AppDesignRequest,
  ImageListing,
  ImageMethods,
  ImageModelChoice,
  ImageSummary,
} from "@/api/types";
import { flushAppState, updateAppState, useAppState } from "@/app/state";
import { openImage } from "@/app/tabs";
import { CallCard } from "@/features/activity/CallCard";
import { CallDialog } from "@/features/activity/CallDialog";
import { conversationOf } from "@/features/activity/lib/conversation";
import { currentCall } from "@/features/activity/lib/parseRun";
import type { Runs } from "@/features/activity/lib/runs";
import type { ImageCall } from "@/features/activity/lib/threadTypes";
import { sentTurn, useSentTurn } from "@/features/activity/lib/useSentTurn";
import {
  clearGuides,
  clearMarks,
  uploadMask,
  useCanvas,
  useGuides,
  type CanvasMode,
} from "@/features/canvas/lib/canvas";
import { useSourceFrame } from "@/features/canvas/lib/frames";
import { messageOf, sentMark } from "@/features/canvas/lib/marks";
import type { Shown } from "@/features/images/lib/viewed";
import {
  clearReferences,
  sentReferences,
  useReferences,
} from "@/features/references/lib/store";
import { AgentConversation } from "@/features/request/AgentConversation";
import { AgentRows } from "@/features/request/AgentPicker";
import { ElevenLabsSignIn } from "@/features/request/ElevenLabs";
import { ImagePicker, ImageRows } from "@/features/request/ImagePicks";
import { NewAgentForm } from "@/features/request/NewAgentForm";
import { NewImageName } from "@/features/request/NewImageName";
import {
  designProblemOf,
  fillEditor,
  NO_PICKS,
  offeredBy,
  takenOf,
  type ImagePicks,
} from "@/features/request/lib/design";
import {
  draftOf,
  dropDraft,
  updateDraft,
  useDraft,
} from "@/features/request/lib/drafts";
import { agentOf } from "@/features/request/lib/drawing";
import { choiceLabel, takesOf } from "@/features/request/lib/models";
import {
  folderIn,
  freeNewName,
  isAnimation,
  typedName,
} from "@/features/request/lib/naming";
import { earlierPrompts } from "@/features/request/lib/prompts";
import { designModel } from "@/features/request/lib/resolve";
import { sessionOf, useResume } from "@/features/request/lib/sessions";
import type { Sheet } from "@/features/request/lib/sheets";
import { describe } from "@/lib/errors";

function updateDesign(change: Partial<AppDesignRequest>) {
  updateAppState((current) => ({
    ...current,
    design: { ...current.design, ...change },
  }));
}

/**
 * Creating and editing an image through an agent. A new image is asked for with a form, as a new drawing is; one
 * already made is a conversation that stays with it: what was asked, what the agent said and did, each image call
 * that was made, and a message box that starts the agent or, while it works, steers it. An image call opens in full,
 * and opens in the editor to be changed.
 */
export function ImagePane({
  methods,
  listing,
  image,
  shown,
  runs,
  mode,
  newKey,
  onCreated,
  onChanged,
  onView,
  onSheet,
}: {
  methods: ImageMethods;
  listing: ImageListing | null;
  /** The image in view; none for a new image. */
  image: ImageSummary | null;
  shown: Shown | null;
  runs: Runs;
  mode: CanvasMode | null;
  /** What a new image's message is kept under. */
  newKey: string;
  onCreated: (name: string) => Promise<void>;
  onChanged: () => Promise<void>;
  onView: (version: string | null) => void;
  /** Open the editor of an image call over the pane. */
  onSheet: (sheet: Sheet) => void;
}) {
  const { state } = useAppState();
  const key = image ? image.name : newKey;
  const draft = useDraft(key);
  const references = useReferences(key);
  const guides = useGuides(key, shown?.picture?.key ?? null);
  const { numbered } = useCanvas();
  const frame = useSourceFrame(image, shown, mode);
  const resume = useResume(key);
  const [opened, setOpened] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [stopping, setStopping] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const agent = agentOf(state.design, methods.design);
  const imageModel = designModel(state.design, methods, image?.name ?? null);
  // Left to the order in Settings until the person picks a model, and again once they pick Default.
  const byDefault = {
    picked:
      state.design.image_provider === null && state.design.image_model === null,
    onPick: () => updateDesign({ image_provider: null, image_model: null }),
  };
  const model = {
    value: imageModel,
    onProvider: (image_provider: ImageModelChoice["provider"]) =>
      updateDesign({
        image_provider,
        // ChatGPT has none, so the one picked before it stays for the provider picked after it.
        image_model: imageModel.model ?? state.design.image_model,
      }),
    onModel: (image_model: string) =>
      updateDesign({ image_provider: imageModel.provider, image_model }),
    methods,
    byDefault,
  };
  // The shape picked for a new image is not what an edit of another one is given, so an edit has its own.
  const offered = offeredBy(
    imageModel,
    methods,
    image !== null && isAnimation(image.name),
  );
  const picks = takenOf(
    image ? { ...state.design, ...draft.shape } : state.design,
    offered,
  );
  const pick = (change: Partial<ImagePicks>) => {
    if (!image) {
      updateDesign(change);
      return;
    }
    const shape = (name: string) => name in draft.shape;
    const changes = Object.entries(change);
    updateDraft(key, {
      shape: {
        ...draft.shape,
        ...Object.fromEntries(changes.filter(([name]) => shape(name))),
      },
    });
    updateDesign(Object.fromEntries(changes.filter(([name]) => !shape(name))));
  };
  const conversation = useMemo(
    () => (image ? conversationOf(image, runs) : []),
    [image, runs],
  );
  const turn = useSentTurn(key, conversation);
  const calls = conversation.flatMap((run) =>
    run.blocks.flatMap((block) => (block.kind === "call" ? [block.call] : [])),
  );
  const designing = image?.design?.status === "running";
  const working = designing || image?.status === "running";
  const lastAgent = conversation.findLast((run) => run.kind === "agent");
  const lastRun = conversation.at(-1);
  const ranOn = lastAgent?.request.agent_provider;
  const session = sessionOf(
    typeof ranOn === "string" ? ranOn : null,
    agent.provider,
    resume,
    "the image's history",
  );
  const { formats } = takesOf(imageModel, methods);
  const format = formats.includes(state.request.format)
    ? state.request.format
    : formats[0];
  const folder = folderIn(listing, draft.folder);
  const typed = draft.name ?? freeNewName(listing, format, folder);
  const bare = typedName(typed, folder);
  const name = image ? image.name : bare === "" ? null : `${bare}${format}`;
  const marks = image && mode === "markup" ? guides.marks : [];
  const message = messageOf(draft.message, marks);
  const edited = shown && !shown.file ? (shown.version?.id ?? null) : null;
  const problem = designProblemOf(
    name,
    message,
    methods,
    imageModel,
    listing,
    references,
    designing,
    image === null,
  );
  const agentLabel = (model: string) =>
    methods.design.models.find((each) => each.id === model)?.label ?? model;
  const modelLabel = ({ provider, model }: ImageCall) =>
    choiceLabel({ provider, model }, methods);

  const send = async () => {
    if (problem !== null || sending || name === null) {
      return;
    }
    setSending(true);
    setFailure(null);
    const sent = sentReferences(references);
    const sentMarks = marks.map((mark) => sentMark(mark, numbered));
    // A turn on the image shows in the thread at once, and the message leaves the box, while its run starts.
    const starts = image !== null && !designing;
    if (starts) {
      turn.send(
        sentTurn(
          conversation,
          message,
          sentMarks,
          {
            model: agent.model,
            reasoning_effort: agent.effort,
            resumed: session.continuing,
          },
          "agent",
        ),
      );
      updateDraft(key, { message: "" });
    }
    try {
      // The server sends only references it knows the app offers, a pin among them once the pin is saved.
      await flushAppState();
      if (designing && image) {
        await steerImage({
          name,
          message,
          ...(sent.length > 0 ? { references: sent } : {}),
          ...(sentMarks.length > 0 ? { marks: sentMarks } : {}),
        });
        clearMarks(image.name);
        updateDraft(key, { message: "" });
      } else {
        const mask =
          image &&
          mode === "mask" &&
          guides.painted > 0 &&
          shown &&
          shown.width !== null &&
          shown.height !== null
            ? await uploadMask(image.name, shown.width, shown.height)
            : null;
        const started = await designImage({
          prompt: message,
          name,
          ...(sent.length > 0 ? { references: sent } : {}),
          ...(sentMarks.length > 0 ? { marks: sentMarks } : {}),
          ...(mask ? { mask: mask.upload } : {}),
          ...(image && edited ? { version: edited } : {}),
          ...(image && frame !== null ? { frame } : {}),
          resume_session: session.continuing,
          image_provider: imageModel.provider,
          ...(imageModel.model ? { image_model: imageModel.model } : {}),
          ...Object.fromEntries(
            Object.entries(picks).filter(([, value]) => value !== null),
          ),
          agent_provider: agent.provider,
          model: agent.model,
          reasoning_effort: agent.effort,
        });
        if (image) {
          turn.started(started.run_id);
          clearGuides(image.name);
          // What the agent makes lands in the image's file, so that is what shows while it works.
          onView(null);
          await onChanged();
        } else {
          await onCreated(started.name);
          dropDraft(key);
        }
      }
      clearReferences(key);
    } catch (cause) {
      if (starts) {
        turn.failed();
        // The message goes back in the box, unless another was written there meanwhile.
        if (draftOf(key).message === "") {
          updateDraft(key, { message: draft.message });
        }
      }
      setFailure(
        `${designing ? "The message did not reach the agent." : "The agent did not start."} ${describe(cause)}`,
      );
    } finally {
      setSending(false);
    }
  };

  const stop = async () => {
    if (!image) {
      return;
    }
    setStopping(true);
    setFailure(null);
    try {
      await cancelImage(image.name);
    } catch (cause) {
      setFailure(`Could not stop it. ${describe(cause)}`);
    } finally {
      setStopping(false);
    }
  };

  const edit = (call: ImageCall) => {
    fillEditor(key, call, methods);
    setOpened(null);
    onSheet({ title: "Image call", filled: true });
  };

  // A new image is asked for as a new drawing is; once it is made, it is a conversation with its agent.
  if (!image) {
    return (
      <NewAgentForm
        draftKey={key}
        header={
          <div className="flex shrink-0 flex-col gap-2 border-b border-line p-3">
            <div className="flex items-center gap-2.5">
              <NewImageName
                draftKey={newKey}
                listing={listing}
                folder={folder}
                typed={typed}
                extension={format}
              />
            </div>
            <AgentRows agent={agent} picks="design" methods={methods} />
            <ImageRows
              model={model}
              offered={offered}
              picks={picks}
              onPick={pick}
            />
            <ElevenLabsSignIn wanted={imageModel.provider === "elevenlabs"} />
          </div>
        }
        prompt={draft.message}
        onPromptChange={(message) => updateDraft(key, { message })}
        placeholder="Describe the image: subject, composition, style, and anything it must not have"
        prompts={earlierPrompts(
          { image: null, name: bare, from: null },
          runs,
          listing,
        )}
        references={references}
        listing={listing}
        source={null}
        edited={null}
        failure={failure}
        onDismissFailure={() => setFailure(null)}
        onError={setFailure}
        problem={problem}
        sending={sending}
        onSubmit={() => void send()}
      />
    );
  }

  return (
    <AgentConversation
      draftKey={key}
      image={image}
      listing={listing}
      runs={turn.runs}
      agentLabel={agentLabel}
      viewing={shown?.version?.id ?? null}
      onView={onView}
      renderCall={(call) => (
        <CallCard
          call={call}
          here={call.name === image.name}
          label={modelLabel}
          onOpen={() => setOpened(call.id)}
          onOpenImage={() => openImage(call.name, "keep")}
        />
      )}
      onOpenVersion={(name, version) => openImage(name, "keep", version)}
      live={
        working && lastRun
          ? {
              since:
                (designing ? lastAgent : lastRun)?.started ?? lastRun.started,
              current: designing ? currentCall(lastAgent) : null,
              stopping,
              onStop: () => void stop(),
            }
          : null
      }
      failure={failure}
      onDismissFailure={() => setFailure(null)}
      problem={problem}
      footerBanner={
        <div className="not-empty:mb-2.5">
          <ElevenLabsSignIn wanted={imageModel.provider === "elevenlabs"} />
        </div>
      }
      composerLabel="Message to the agent"
      placeholder={
        designing
          ? "Steer the agent while it works"
          : `Describe a change to ${image.name}`
      }
      message={draft.message}
      onMessageChange={(message) => updateDraft(key, { message })}
      marks={marks}
      references={references}
      edited={edited}
      sending={sending}
      sendLabel={designing ? "Send to the working agent" : "Send"}
      onSend={() => void send()}
      agent={agent}
      picks="design"
      methods={methods}
      session={session}
      controls={
        <ImagePicker
          model={model}
          offered={offered}
          picks={picks}
          onPick={pick}
          onReset={() => {
            byDefault.onPick();
            pick(NO_PICKS);
          }}
        />
      }
    >
      <CallDialog
        call={calls.find((call) => call.id === opened) ?? null}
        label={modelLabel}
        onClose={() => setOpened(null)}
        onEdit={edit}
      />
    </AgentConversation>
  );
}
