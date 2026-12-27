import type { ImageEvent, ImageRunStatus, ImageSummary } from "@/api/types";
import type { IconName } from "@/components/ui/icon";
import type { RunFacts, Runs } from "@/features/activity/lib/runs";
import {
  markChips,
  sender,
  strings,
  text,
  type Block,
  type Call,
  type Chip,
  type Run,
} from "@/features/activity/lib/threadTypes";
import { osBaseName } from "@/lib/paths";

const IMAGE = /\.(png|jpe?g|gif|webp)$/i;
// The command that builds a drawing, which reads better as what it makes than as the command.
const BUILD = /svg_image\.build/;
const REFERENCE = /(?:^|\/)reference-(\d+)\.\w+$/;
// The tool's own commands that send an image call, which show as the call and not as a line of shell.
const GENERATE =
  /image-design\s+generate-(?:openai|chatgpt|elevenlabs)-image\b/;
// Asking one of them for its help sends no image call.
const HELP = /(?:^|\s)(?:--help|-h)(?=$|[\s"'|;&)])/;
const NAMED = /--name\s+("[^"]+"|\S+)/;

/** A tool's verb for done and for under way, and its icon, by the name the agent gives the tool. */
const TOOLS: Record<string, { done: string; doing: string; icon: IconName }> = {
  Bash: { done: "Ran", doing: "Running", icon: "terminal" },
  PowerShell: { done: "Ran", doing: "Running", icon: "terminal" },
  Read: { done: "Read", doing: "Reading", icon: "file" },
  Edit: { done: "Edited", doing: "Editing", icon: "file-edit" },
  MultiEdit: { done: "Edited", doing: "Editing", icon: "file-edit" },
  Write: { done: "Wrote", doing: "Writing", icon: "file-edit" },
  Glob: { done: "Searched", doing: "Searching", icon: "search" },
  Grep: { done: "Searched", doing: "Searching", icon: "search" },
  commandExecution: { done: "Ran", doing: "Running", icon: "terminal" },
  Skill: { done: "Read the skill", doing: "Reading the skill", icon: "file" },
  fileChange: { done: "Edited", doing: "Editing", icon: "file-edit" },
  webSearch: { done: "Searched", doing: "Searching", icon: "search" },
};
const LOOK = { done: "Looked at", doing: "Looking at", icon: "image" as const };
const BUILT = { done: "Built", doing: "Building", icon: "terminal" as const };
const GENERATED = {
  done: "Generated",
  doing: "Generating",
  icon: "image" as const,
};
// The arguments that name what a call works on, in the order they are looked for.
const TARGET_ARGUMENTS = [
  "file_path",
  "path",
  "command",
  "pattern",
  "query",
  "url",
  "description",
  "skill",
  "prompt",
];

function firstLine(value: string): string {
  return value.trim().split("\n")[0]?.trim() ?? "";
}

/** The references among `paths`, which the tool names `reference-1` and so on in the order they were given. */
function referenceChips(paths: string[]): Chip[] {
  return paths.flatMap((path) => {
    const found = REFERENCE.exec(path.replaceAll("\\", "/"));
    return found
      ? [{ kind: "reference" as const, path, label: `reference ${found[1]}` }]
      : [];
  });
}

function asked(run: RunFacts): Block {
  const folder = text(run.request.run_folder);
  const given =
    folder === null
      ? []
      : strings(run.request.images).map((image) => `${folder}/${image}`);
  return {
    kind: "message",
    key: `${run.id}:asked`,
    sender: sender(run.request.origin),
    text: run.prompt,
    chips: [...markChips(run.request.marks), ...referenceChips(given)],
    steering: false,
    failed: null,
  };
}

function steered(event: ImageEvent): Block {
  return {
    kind: "message",
    key: `${event.run_id}:steered:${event.time}`,
    sender: sender(event.data.origin),
    text: text(event.data.message) ?? "",
    chips: [
      ...markChips(event.data.marks),
      ...referenceChips(strings(event.data.references)),
    ],
    steering: true,
    failed: text(event.data.error),
  };
}

/** What a call works on, from what it was called with. */
function targetOf(name: string, input: Record<string, unknown>): string {
  if (name === "fileChange" && Array.isArray(input.changes)) {
    return input.changes
      .map((change: Record<string, unknown>) =>
        osBaseName(text(change.path) ?? ""),
      )
      .filter(Boolean)
      .join(", ");
  }
  for (const argument of TARGET_ARGUMENTS) {
    const value = text(input[argument]);
    if (value?.trim()) {
      return argument.includes("path") ? osBaseName(value) : firstLine(value);
    }
  }
  return "";
}

/** Whether a command sends an image call with one of the tool's own commands. */
function generates(command: string): boolean {
  const found = GENERATE.exec(command);
  return (
    found !== null && !HELP.test(command.slice(found.index + found[0].length))
  );
}

function wordsOf(
  name: string,
  target: string,
  command: string,
): { done: string; doing: string; icon: IconName } {
  if (TOOLS[name]?.icon === "terminal" && BUILD.test(command)) {
    return BUILT;
  }
  if (TOOLS[name]?.icon === "terminal" && generates(command)) {
    return GENERATED;
  }
  if ((name === "Read" && IMAGE.test(target)) || name === "imageView") {
    return LOOK;
  }
  return TOOLS[name] ?? { done: name, doing: name, icon: "terminal" };
}

export function toolCall(runId: string, event: ImageEvent): Call {
  const data = (event.data.data ?? {}) as Record<string, unknown>;
  const name = text(data.tool_name) ?? "";
  const input =
    data.arguments && typeof data.arguments === "object"
      ? (data.arguments as Record<string, unknown>)
      : {};
  const target = targetOf(name, input);
  const words = wordsOf(name, target, text(input.command) ?? "");
  return {
    kind: "tool",
    key: `${runId}:${text(data.tool_call_id) ?? event.time}`,
    name,
    verb: words.done,
    doing: words.doing,
    icon: words.icon,
    target:
      words === BUILT
        ? "image.svg"
        : words === GENERATED
          ? (NAMED.exec(text(input.command) ?? "")?.[1] ?? "").replaceAll(
              '"',
              "",
            )
          : target,
    state: "running",
    started: event.time,
    finished: null,
    error: null,
    input,
    output: null,
    summary: null,
    looked:
      words === LOOK
        ? (text(input.file_path) ?? text(input.path) ?? null)
        : null,
  };
}

/** The first line of a reasoning summary, without the Markdown that makes it a heading. */
function headline(summary: string): string {
  return firstLine(summary)
    .replace(/^#+\s*/, "")
    .replace(/\*\*|__/g, "")
    .trim();
}

export function reasoning(
  runId: string,
  event: ImageEvent,
  summary: string,
): Call {
  return {
    kind: "reasoning",
    key: `${runId}:reasoning:${event.time}`,
    name: "",
    verb: "Reasoned",
    doing: "Reasoning",
    icon: "thought",
    target: headline(summary),
    state: "running",
    started: event.time,
    finished: null,
    error: null,
    input: {},
    output: null,
    summary,
    looked: null,
  };
}

function latestOf(times: string[]): string | null {
  let latest: string | null = null;
  for (const time of times) {
    if (latest === null || Date.parse(time) > Date.parse(latest)) {
      latest = time;
    }
  }
  return latest;
}

/** One run's blocks: its request, what its agent said and did, how it ended, and what it made. */
export function runOf(
  facts: RunFacts,
  number: number,
  live: boolean,
  /** How the run ended, when its events do not say. */
  ending: ImageRunStatus | null,
  /** What came of the run besides its own events, such as the image calls its agent made, each placed by its time. */
  children: { time: string; blocks: Block[] }[] = [],
  credits: number | null = null,
): Run {
  const run: Run = {
    id: facts.id,
    number,
    started: facts.started,
    request: facts.request,
    blocks: [asked(facts)],
    calls: [],
    live,
  };
  const byKey = new Map<string, Call>();
  const results: Block[] = [];
  const childTimes = children.map((child) => Date.parse(child.time));
  const every: Call[] = [];
  const waiting = [...children].sort(
    (a, b) => Date.parse(a.time) - Date.parse(b.time),
  );
  const placeUntil = (time: string | null) => {
    while (
      waiting.length > 0 &&
      (time === null || Date.parse(waiting[0].time) <= Date.parse(time))
    ) {
      run.blocks.push(...(waiting.shift()?.blocks ?? []));
    }
  };
  // The reasoning nothing has followed yet, which whatever comes next ends.
  let thinking: Call | null = null;
  const stepsIn = (time: string): Extract<Block, { kind: "steps" }> => {
    const last = run.blocks.at(-1);
    if (last?.kind === "steps") {
      return last;
    }
    const block = {
      kind: "steps" as const,
      key: `${run.id}:${run.blocks.length}`,
      calls: [],
      started: time,
      finished: null,
      state: "done" as const,
      latest: false,
    };
    run.blocks.push(block);
    return block;
  };
  for (const event of facts.events.slice(1)) {
    // A run's ending comes after everything it started.
    placeUntil(
      event.kind === "finished" || event.kind === "failed" ? null : event.time,
    );
    if (thinking) {
      thinking.finished = event.time;
      thinking = null;
    }
    if (event.kind === "agent") {
      const kind = text(event.data.kind);
      const data = (event.data.data ?? {}) as Record<string, unknown>;
      const said = text(event.data.text) ?? "";
      if (kind === "tool_call") {
        const call = toolCall(run.id, event);
        byKey.set(call.key, call);
        every.push(call);
        stepsIn(event.time).calls.push(call);
      } else if (kind === "tool_result") {
        const call = byKey.get(`${run.id}:${text(data.tool_call_id) ?? ""}`);
        if (call) {
          call.finished = event.time;
          call.output = text(data.result);
          call.state = data.success === false ? "failed" : "done";
          call.error =
            data.success === false
              ? firstLine(call.output ?? "") || "It failed."
              : null;
        }
      } else if (kind === "reasoning" && said.trim()) {
        thinking = reasoning(run.id, event, said);
        every.push(thinking);
        stepsIn(event.time).calls.push(thinking);
      } else if (kind === "message" && said.trim()) {
        run.blocks.push({
          kind: "said",
          key: `${run.id}:said:${event.time}`,
          text: said,
        });
      }
    } else if (event.kind === "steered") {
      run.blocks.push(steered(event));
    } else if (event.kind === "version") {
      const id = text(event.data.id);
      if (id !== null) {
        results.push({
          kind: "result",
          key: `${run.id}:${id}`,
          version: id,
          name: null,
        });
      }
    } else if (event.kind === "finished" || event.kind === "failed") {
      const status = facts.status ?? "failed";
      run.blocks.push({
        kind: "ended",
        key: `${run.id}:ended`,
        status: status === "running" ? "failed" : status,
        ended: event.time,
        error: facts.error,
        usage: facts.usage,
        credits,
      });
    }
  }
  // A run whose process ended before the run did says so only in its record.
  if (
    !live &&
    ending !== null &&
    ending !== "running" &&
    !run.blocks.some((block) => block.kind === "ended")
  ) {
    run.blocks.push({
      kind: "ended",
      key: `${run.id}:ended`,
      status: ending,
      ended: null,
      error: null,
      usage: null,
      credits,
    });
  }
  placeUntil(null);
  run.blocks.push(...results);
  // A step that sent an image call shows as the call's card, which a child of the run started while it ran is. One
  // that started none, as one refused before it was sent, stays a step.
  const sent = (call: Call) =>
    call.verb === GENERATED.done &&
    childTimes.some(
      (time) =>
        time >= Date.parse(call.started) &&
        (call.finished === null || time <= Date.parse(call.finished)),
    );
  for (const block of run.blocks) {
    if (block.kind === "steps") {
      block.calls = block.calls.filter((call) => !sent(call));
    }
  }
  run.blocks = run.blocks.filter(
    (block) => block.kind !== "steps" || block.calls.length > 0,
  );
  const lastBlock = run.blocks
    .filter((block) => block.kind !== "result")
    .at(-1);
  for (const call of every) {
    if (call.state === "running" && call.finished === null && !live) {
      call.state = "unfinished";
    } else if (call.state === "running" && call.finished !== null) {
      call.state = "done";
    }
  }
  run.calls.push(...every);
  for (const block of run.blocks) {
    if (block.kind !== "steps") {
      continue;
    }
    const states = block.calls.map((call) => call.state);
    block.state = states.includes("failed")
      ? "failed"
      : states.includes("running")
        ? "running"
        : "done";
    block.finished = latestOf(
      block.calls.map((call) => call.finished ?? call.started),
    );
    block.latest = live && lastBlock === block;
  }
  return run;
}

/** A drawing's runs, oldest first, from its activity. */
export function runsOf(drawing: ImageSummary, runs: Runs): Run[] {
  const last = drawing.last_run?.id ?? null;
  return [...runs.values()].map((facts, index) => {
    const isLast = facts.id === last;
    return runOf(
      facts,
      index + 1,
      isLast && drawing.status === "running",
      isLast ? drawing.status : null,
    );
  });
}

/** The call a working run is on now, and which of its calls that is, counting from 1. */
export function currentCall(
  run: Run | undefined,
): { call: Call; number: number } | null {
  if (!run) {
    return null;
  }
  for (let index = run.calls.length - 1; index >= 0; index -= 1) {
    if (run.calls[index].state === "running") {
      return { call: run.calls[index], number: index + 1 };
    }
  }
  return null;
}
