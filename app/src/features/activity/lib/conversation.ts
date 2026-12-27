import type { ImageProvider, ImageSummary } from "@/api/types";
import { runOf } from "@/features/activity/lib/parseRun";
import type { RunFacts, Runs } from "@/features/activity/lib/runs";
import {
  sender,
  strings,
  text,
  type Block,
  type CallRole,
  type ImageCall,
  type Run,
} from "@/features/activity/lib/threadTypes";

const DESIGN = "design";
const ROLES: [RegExp, CallRole][] = [
  [/(?:^|\/)image\.\w+$/, "source"],
  [/(?:^|\/)marked\.\w+$/, "marked-copy"],
  [/(?:^|\/)marks\.\w+$/, "marks"],
  [/(?:^|\/)mask\.\w+$/, "mask"],
];
// What a call set that a card shows, in the order it shows them.
const PARAMETERS = [
  "quality",
  "complexity",
  "size",
  "aspect_ratio",
  "resolution",
  "background",
  "thinking_level",
  "frames",
  "frame_ms",
  "compression",
  "transparent",
  "reasoning_effort",
];

function shownValue(value: unknown): string | null {
  if (Array.isArray(value)) {
    return value.join("x");
  }
  return typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean"
    ? String(value)
    : null;
}

function isDesign(facts: RunFacts): boolean {
  return facts.request.method === DESIGN;
}

/** What image calls cost in ElevenLabs's credits; null when none went there. */
function creditsOf(calls: RunFacts[]): number | null {
  const costs = calls.flatMap((call) => call.usage?.credits ?? []);
  return costs.length > 0 ? costs.reduce((sum, cost) => sum + cost, 0) : null;
}

/** The versions a run made, by their ids, in the order it made them, and for a draft on `image` the one it was kept as. */
function versionsOf(facts: RunFacts, image: ImageSummary): string[] {
  const made = facts.events.flatMap((event) => {
    const id = event.kind === "version" ? text(event.data.id) : null;
    return id === null ? [] : [id];
  });
  // A draft is kept after its run has ended, so the version, which names the draft's run, tells it.
  const kept =
    text(facts.request.draft) !== null &&
    (text(facts.request.name) ?? image.name) === image.name
      ? image.versions
          .filter((version) => version.run_id === facts.id)
          .map((version) => version.id)
      : [];
  return [...made, ...kept];
}

/** A run as the image call it is. */
export function callOf(
  facts: RunFacts,
  image: ImageSummary,
  /** Whether its process is still at it. */
  live: boolean,
): ImageCall {
  const request = facts.request;
  const folder = text(request.run_folder);
  const located = (path: string) =>
    folder === null ? path : `${folder}/${path}`;
  const images: ImageCall["images"] = strings(request.images).map((path) => ({
    path: located(path),
    role: ROLES.find(([pattern]) => pattern.test(path))?.[1] ?? "reference",
  }));
  for (const [field, role] of [
    ["markup", "marks"],
    ["mask", "mask"],
  ] as const) {
    const path = text(request[field]);
    if (path !== null) {
      images.push({ path: located(path), role });
    }
  }
  const provider = (text(request.method) ?? "openai") as ImageProvider;
  const sentTo = facts.events.find((event) => event.kind === "sent");
  const draft = text(request.draft);
  const status = facts.status as string | null;
  const state =
    status === "done" ? "sent" : status === null && live ? "sending" : "failed";
  return {
    id: facts.id,
    name: text(request.name) ?? image.name,
    agent: text(request.parent) !== null,
    parentImage: text(request.parent_image),
    sender: sender(request.origin),
    provider,
    model: provider === "chatgpt" ? null : text(request.model),
    nodeUrl: text(sentTo?.data.node_url),
    edits: images.some((each) => each.role === "source"),
    prompt: facts.prompt,
    images,
    parameters: PARAMETERS.flatMap((name) => {
      const value = shownValue(request[name]);
      return value === null || value === "auto" || value === "false"
        ? []
        : [[name, value] as [string, string]];
    }),
    state,
    stopped: state === "failed" && status === "cancelled",
    started: facts.started,
    finished: facts.finished,
    usage: facts.usage,
    error:
      state !== "failed"
        ? null
        : (facts.error ??
          (status === "cancelled"
            ? "It was stopped."
            : status === "timed-out"
              ? "It ran out of time."
              : "It stopped before it finished.")),
    versions: versionsOf(facts, image),
    preview: state === "sending" ? (facts.previews.at(-1) ?? null) : null,
    draft:
      draft === null
        ? null
        : {
            path: draft,
            made: facts.events.some((event) => event.kind === "draft"),
          },
  };
}

/** A call's card, then each version it made, of this image or of the other one it was for. */
export function callBlocks(call: ImageCall, image: ImageSummary): Block[] {
  return [
    { kind: "call", key: `${call.id}:call`, call },
    ...call.versions.map((version) => ({
      kind: "result" as const,
      key: `${call.id}:${version}`,
      version,
      name: call.name === image.name ? null : call.name,
    })),
  ];
}

/**
 * An image's conversation, oldest first, from its activity: each turn of the agent with the image calls it made
 * where it made them, and each image call nobody's agent made as a turn of its own.
 */
export function conversationOf(image: ImageSummary, runs: Runs): Run[] {
  const all = [...runs.values()];
  const liveDesign =
    image.design?.status === "running" ? image.design.run_id : null;
  const lastRun = image.status === "running" ? image.last_run?.id : null;
  const design = all.filter(isDesign);
  const calls = all.filter((facts) => !isDesign(facts));
  const conversation: Run[] = [];
  for (const facts of design) {
    const live = facts.id === liveDesign;
    const made = calls.filter((call) => text(call.request.parent) === facts.id);
    const children = made.map((call) => ({
      time: call.started,
      blocks: callBlocks(
        callOf(
          call,
          image,
          call.id === lastRun || (live && call.finished === null),
        ),
        image,
      ),
    }));
    const run = runOf(
      facts,
      0,
      live,
      facts.id === image.design?.run_id ? image.design.status : null,
      children,
      creditsOf(made),
    );
    run.kind = "agent";
    run.fresh =
      !facts.request.resumed &&
      design.some(
        (other) => Date.parse(other.started) < Date.parse(facts.started),
      );
    const since = strings(facts.request.since).length;
    if (since > 0) {
      run.blocks.splice(1, 0, {
        kind: "note",
        key: `${facts.id}:since`,
        text:
          since === 1
            ? "Told of 1 call made since its last turn."
            : `Told of ${since} calls made since its last turn.`,
      });
    }
    conversation.push(run);
  }
  const ours = new Set(design.map((facts) => facts.id));
  for (const facts of calls) {
    const parent = text(facts.request.parent);
    if (parent !== null && ours.has(parent)) {
      continue;
    }
    const call = callOf(facts, image, facts.id === lastRun);
    conversation.push({
      id: facts.id,
      number: 0,
      started: facts.started,
      request: facts.request,
      blocks: callBlocks(call, image),
      calls: [],
      live: call.state === "sending",
      kind: "call",
    });
  }
  conversation.sort((a, b) => Date.parse(a.started) - Date.parse(b.started));
  conversation.forEach((run, index) => {
    run.number = index + 1;
  });
  return conversation;
}
