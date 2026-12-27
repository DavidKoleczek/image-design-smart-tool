import type { ImageProvider, ImageRunStatus, ImageUsage } from "@/api/types";
import type { IconName } from "@/components/ui/icon";
import { MARK_COLORS, type MarkColor } from "@/features/canvas/lib/marks";

export const APP = "app";

export type CallState = "running" | "done" | "failed" | "unfinished";

/**
 * One step as a row shows it: a plain verb, what it worked on, and how it went. A tool call, with what it was called
 * with and what came back; or a stretch of reasoning, with the agent's own summary of it.
 */
export type Call = {
  kind: "tool" | "reasoning";
  key: string;
  /** The tool's name, as the agent called it. */
  name: string;
  verb: string;
  doing: string;
  icon: IconName;
  target: string;
  state: CallState;
  started: string;
  finished: string | null;
  error: string | null;
  input: Record<string, unknown>;
  output: string | null;
  summary: string | null;
  /** The image a step looked at, by its path on the machine the app runs on; null for any other step. */
  looked: string | null;
};

/** What a message was given besides its text: a mark on the drawing, or a reference. */
export type Chip =
  | {
      kind: "mark";
      number: number;
      color: MarkColor;
      shape: string;
      /** What was written at it, "" for nothing. */
      note: string;
    }
  | { kind: "reference"; path: string; label: string };

/** What an image in an image call is sent as. */
export type CallRole =
  "source" | "marked-copy" | "reference" | "marks" | "mask";

/** One request to an image model, as a card shows it: exactly what was sent, or would be, and how it went. */
export type ImageCall = {
  /** The id of the run that is the call. */
  id: string;
  /** The image it is for, which need not be the one whose conversation it shows in. */
  name: string;
  /** Whether the agent wrote it; a person otherwise, from the app or the command line. */
  agent: boolean;
  /** The id of the image whose agent wrote it, when an agent did. */
  parentImage: string | null;
  /** Who sent it, when the agent did not. */
  sender: string;
  /** The provider it went to, and the image model there; null for ChatGPT, which chooses its own. */
  provider: ImageProvider;
  model: string | null;
  /** Where the image is in ElevenLabs, once it is being made there. */
  nodeUrl: string | null;
  /** Whether it changes an image that exists. */
  edits: boolean;
  prompt: string;
  /** In the order they are sent, by where each is kept. */
  images: { path: string; role: CallRole }[];
  /** What it set, by the name the method records each under. */
  parameters: [string, string][];
  state: "sending" | "sent" | "failed";
  /** Whether it failed because it was stopped. */
  stopped: boolean;
  started: string;
  finished: string | null;
  usage: ImageUsage | null;
  error: string | null;
  /** The versions it made, and for a draft the one it was kept as. */
  versions: string[];
  /** The in-progress image it sent last, by its index, while it is still sending. */
  preview: number | null;
  /** For a draft, which leaves the image as it is: the file it keeps its image in, and whether it has made it. */
  draft: { path: string; made: boolean } | null;
};

/** What one part of a run shows as, in order. */
export type Block =
  | {
      kind: "message";
      key: string;
      sender: string;
      text: string;
      chips: Chip[];
      /** Whether it was sent to the agent while it worked. */
      steering: boolean;
      /** Why it did not reach the agent, when it did not. */
      failed: string | null;
    }
  | { kind: "said"; key: string; text: string }
  | {
      kind: "steps";
      key: string;
      calls: Call[];
      started: string;
      finished: string | null;
      state: "running" | "done" | "failed";
      /** Nothing has followed it yet in a run still working, so it stays open. */
      latest: boolean;
    }
  | {
      kind: "ended";
      key: string;
      status: Exclude<ImageRunStatus, "running">;
      /** None for a run whose process stopped without saying how. */
      ended: string | null;
      error: string | null;
      usage: ImageUsage | null;
      /** What the images its agent made cost in ElevenLabs's credits; null when it made none there. */
      credits: number | null;
    }
  | {
      kind: "result";
      key: string;
      version: string;
      /** The image the version is of, when it is not the one whose conversation this is. */
      name: string | null;
    }
  | { kind: "call"; key: string; call: ImageCall }
  | { kind: "note"; key: string; text: string };

/** One request on a drawing and everything that came of it. */
export type Run = {
  id: string;
  number: number;
  started: string;
  /** What its `started` event says: the request, the model, and whether it continued the session. */
  request: Record<string, unknown>;
  blocks: Block[];
  calls: Call[];
  live: boolean;
  /** In an image's conversation: a turn of the agent, or an image call nobody's agent made. */
  kind?: "agent" | "call";
  /** Whether the agent started a conversation over, having had one on the image before. */
  fresh?: boolean;
};

export function text(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}

export function strings(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((each): each is string => typeof each === "string")
    : [];
}

/** Who sent a request or steering message, by the origin the activity records. */
export function sender(origin: unknown): string {
  if (origin === APP) {
    return "You";
  }
  if (typeof origin === "string" && origin.startsWith("claude-code:")) {
    return "Claude Code";
  }
  return text(origin) ?? "Command line";
}

export function markChips(marks: unknown): Chip[] {
  if (!Array.isArray(marks)) {
    return [];
  }
  return marks.map((mark: Record<string, unknown>, index) => ({
    kind: "mark",
    number: index + 1,
    color: MARK_COLORS.find((each) => each.id === mark.color)?.id ?? "red",
    shape: text(mark.shape) ?? "mark",
    note: text(mark.note) ?? "",
  }));
}
