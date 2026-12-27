import { useState } from "react";

import { cancelImage, drawSvgImage, steerSvgImage } from "@/api/generation";
import type {
  AppSvgRequest,
  ImageListing,
  ImageMethods,
  ImageSummary,
} from "@/api/types";
import { flushAppState, updateAppState, useAppState } from "@/app/state";
import { Section } from "@/components/ui/section";
import { currentCall, runsOf } from "@/features/activity/lib/parseRun";
import type { Runs } from "@/features/activity/lib/runs";
import { sentTurn, useSentTurn } from "@/features/activity/lib/useSentTurn";
import {
  clearGuides,
  clearMarks,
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
import { BudgetPicker, BudgetRows } from "@/features/request/BudgetControls";
import { NewAgentForm } from "@/features/request/NewAgentForm";
import { RequestTargetHeader } from "@/features/request/RequestTargetHeader";
import {
  draftOf,
  dropDraft,
  updateDraft,
  useDraft,
} from "@/features/request/lib/drafts";
import {
  agentOf,
  budgetsOf,
  changeDrawing,
  conversationOf,
  drawOf,
  drawProblemOf,
  sentDrawing,
  sizeOf,
  useDrawing,
  type Budgets,
} from "@/features/request/lib/drawing";
import {
  DRAWING,
  folderIn,
  freeName,
  freeNewName,
  stem,
  typedName,
  type Source,
  type Target,
} from "@/features/request/lib/naming";
import { earlierPrompts } from "@/features/request/lib/prompts";
import { sessionOf, useResume } from "@/features/request/lib/sessions";
import { describe } from "@/lib/errors";

function updateSvg(change: Partial<AppSvgRequest>) {
  updateAppState((current) => ({
    ...current,
    svg: { ...current.svg, ...change },
  }));
}

/**
 * Drawing an SVG with an agent. A new drawing is a form like an image model's request; one already made is a
 * conversation: its activity, and a message box that starts a run or, while one works, steers it.
 */
export function DrawPane({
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
}) {
  const { state } = useAppState();
  const options = state.svg;
  const key = image ? image.name : newKey;
  const draft = useDraft(key);
  const newDraft = useDraft(newKey);
  const references = useReferences(key);
  const guides = useGuides(key, shown?.picture?.key ?? null);
  const { numbered } = useCanvas();
  const drawing = useDrawing(key);
  const resume = useResume(key);
  const [sending, setSending] = useState(false);
  const [stopping, setStopping] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const [budgetOpen, setBudgetOpen] = useState(true);

  const folder = folderIn(listing, newDraft.folder);
  const typed = newDraft.name ?? freeNewName(listing, DRAWING, folder);
  // A version the image's file does not hold is what is drawn from, so it is no reference.
  const edited = shown && !shown.file ? (shown.version?.id ?? null) : null;
  const editing = image !== null && image.name.toLowerCase().endsWith(DRAWING);
  // Of an animation, the frame picked is what the agent is shown.
  const frame = useSourceFrame(image, shown, mode);
  const from: Source | null =
    image && shown && !editing ? { image, shown, frame } : null;
  const target: Target =
    image && shown && editing
      ? { image, shown, frame: null }
      : from
        ? {
            image: null,
            name: freeName(listing, DRAWING, stem(from.image.name)),
            from,
          }
        : { image: null, name: typedName(typed, folder), from: null };
  const agent = agentOf(options, methods.svg);
  const session = sessionOf(
    editing ? (conversationOf(image)?.provider ?? null) : null,
    agent.provider,
    resume,
    "the drawing",
  );
  // A drawing and one made from an image in view keep what is changed for the session; a new one's are remembered.
  const local = editing || from !== null;
  const base = budgetsOf(editing ? image : null, from, options, methods);
  const budgets: Budgets = local ? { ...base, ...drawing.budgets } : base;
  const run = editing ? image.last_run : null;
  const running = editing && image.status === "running" && run !== null;
  const marks = editing && mode === "markup" ? guides.marks : [];
  const message = messageOf(draft.prompt, marks);
  const activity = editing ? runsOf(image, runs) : [];
  const turn = useSentTurn(key, activity);
  const problem = drawProblemOf(
    target,
    message,
    methods,
    listing,
    references,
    running,
  );
  const label = (model: string) =>
    methods.svg.models.find((each) => each.id === model)?.label ?? model;

  const changeBudgets = (change: Partial<Budgets>) => {
    if (local) {
      changeDrawing(key, { budgets: { ...drawing.budgets, ...change } });
    } else {
      updateSvg(change);
    }
  };

  const send = async () => {
    if (problem !== null || sending) {
      return;
    }
    setSending(true);
    setFailure(null);
    const sent = sentReferences(references);
    const sentMarks = marks.map((mark) => sentMark(mark, numbered));
    // A turn on the drawing shows in the thread at once, and the message leaves the box, while its run starts.
    const starts = target.image !== null && !running;
    if (starts) {
      turn.send(
        sentTurn(activity, message, sentMarks, {
          model: agent.model,
          reasoning_effort: agent.effort,
          resumed: session.continuing,
        }),
      );
      updateDraft(key, { prompt: "" });
    }
    try {
      // The server sends only references it knows the app offers, a pin among them once the pin is saved.
      await flushAppState();
      if (running && target.image) {
        await steerSvgImage({
          name: target.image.name,
          message,
          ...(sent.length > 0 ? { references: sent } : {}),
          ...(sentMarks.length > 0 ? { marks: sentMarks } : {}),
        });
        clearMarks(target.image.name);
      } else {
        const started = await drawSvgImage(
          drawOf(
            target,
            message,
            agent,
            options,
            budgets,
            drawing.budgets,
            session.continuing,
            sent,
            sentMarks,
          ),
        );
        sentDrawing(key);
        if (target.image) {
          turn.started(started.run_id);
          clearGuides(target.image.name);
          // What the run makes lands in the drawing's file, so that is what shows while it works.
          onView(null);
          await onChanged();
        } else {
          await onCreated(started.name);
        }
      }
      // What a message was given goes with it; the next one starts empty. A turn's left the box as it was sent, and
      // the next may be in it by now. A new drawing's request was for the drawing alone, which is in view from now on.
      if (!target.image && !target.from) {
        dropDraft(key);
      } else if (!starts) {
        updateDraft(key, { prompt: "" });
      }
      clearReferences(key);
    } catch (cause) {
      if (starts) {
        turn.failed();
        // The message goes back in the box, unless another was written there meanwhile.
        if (draftOf(key).prompt === "") {
          updateDraft(key, { prompt: draft.prompt });
        }
      }
      setFailure(
        `${running ? "The message did not reach the agent." : "The drawing did not start."} ${describe(cause)}`,
      );
    } finally {
      setSending(false);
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
      setFailure(`Could not stop the drawing. ${describe(cause)}`);
    }
  };

  const targetBlock = (
    <RequestTargetHeader
      target={target}
      newKey={newKey}
      listing={listing}
      folder={folder}
      typed={typed}
      extension={DRAWING}
      onUseInNew={onUseInNew}
    >
      {!editing && <AgentRows agent={agent} picks="svg" methods={methods} />}
    </RequestTargetHeader>
  );

  // A new drawing is asked for as an image model is; once the drawing is made, it is a conversation with its agent.
  if (!editing) {
    return (
      <NewAgentForm
        draftKey={key}
        header={targetBlock}
        prompt={draft.prompt}
        onPromptChange={(prompt) => updateDraft(key, { prompt })}
        placeholder="Describe the drawing: subject, composition, style, and anything it must not have"
        prompts={earlierPrompts(target, runs, listing)}
        references={references}
        firstReference={target.from ? 2 : 1}
        listing={listing}
        source={image?.name ?? null}
        edited={edited}
        failure={failure}
        onDismissFailure={() => setFailure(null)}
        onError={setFailure}
        problem={problem}
        sending={sending}
        onSubmit={() => void send()}
      >
        <Section title="Budget" open={budgetOpen} onOpenChange={setBudgetOpen}>
          <div className="flex flex-col gap-2">
            <BudgetRows
              budgets={budgets}
              fixed={false}
              match={from && sizeOf(from)}
              timeout={options.timeout_seconds}
              onChange={changeBudgets}
            />
          </div>
        </Section>
      </NewAgentForm>
    );
  }

  return (
    <AgentConversation
      draftKey={key}
      image={image}
      listing={listing}
      runs={turn.runs}
      agentLabel={label}
      viewing={shown?.version?.id ?? null}
      onView={onView}
      header={targetBlock}
      live={
        running && run
          ? {
              since: activity.at(-1)?.started ?? run.started,
              current: currentCall(activity.at(-1)),
              stopping: stopping === run.id,
              onStop: () => void stop(),
            }
          : null
      }
      failure={failure}
      onDismissFailure={() => setFailure(null)}
      problem={problem}
      composerLabel="Message to the drawing agent"
      placeholder={
        running
          ? "Steer the agent while it works"
          : `Describe a change to ${key}`
      }
      message={draft.prompt}
      onMessageChange={(prompt) => updateDraft(key, { prompt })}
      marks={marks}
      references={references}
      edited={edited}
      sending={sending}
      sendLabel={running ? "Send to the working agent" : "Send"}
      onSend={() => void send()}
      agent={agent}
      picks="svg"
      methods={methods}
      session={session}
      controls={
        <BudgetPicker
          key={key}
          budgets={budgets}
          fixed
          match={null}
          timeout={options.timeout_seconds}
          onChange={changeBudgets}
        />
      }
    />
  );
}
