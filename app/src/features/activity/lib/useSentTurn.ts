import { useState } from "react";

import type { SentMark } from "@/api/types";
import {
  APP,
  markChips,
  sender,
  type Run,
} from "@/features/activity/lib/threadTypes";

/**
 * The turn a message the person sends starts, as the thread shows it before the run is going: the message, and the
 * agent it goes to. An image's agent's turn is `kind` agent.
 */
export function sentTurn(
  conversation: Run[],
  message: string,
  marks: SentMark[],
  request: { model: string; reasoning_effort: string; resumed: boolean },
  kind?: "agent",
): Run {
  const started = new Date().toISOString();
  const id = `sent:${started}`;
  return {
    id,
    number: conversation.length + 1,
    started,
    request,
    blocks: [
      {
        kind: "message",
        key: `${id}:asked`,
        sender: sender(APP),
        text: message,
        chips: markChips(marks),
        steering: false,
        failed: null,
      },
    ],
    calls: [],
    live: true,
    kind,
    fresh:
      kind === "agent" &&
      !request.resumed &&
      conversation.some((run) => run.kind === "agent"),
  };
}

/**
 * The thread as it shows under `key`: `conversation`, and after it the turn a message just sent starts, until the run
 * it starts is among the conversation. Starting a run takes a moment, and the message shows meanwhile.
 */
export function useSentTurn(key: string, conversation: Run[]) {
  const [sent, setSent] = useState<{
    key: string;
    turn: Run;
    runId: string | null;
  } | null>(null);
  // The run is kept a moment before the request that starts it answers with its id, and may be listed by then.
  const shown =
    sent !== null &&
    sent.key === key &&
    !conversation.some(
      (run) =>
        run.id === sent.runId ||
        Date.parse(run.started) >= Date.parse(sent.turn.started),
    );
  return {
    runs: shown ? [...conversation, sent.turn] : conversation,
    /** The message was sent, and starts `turn`. */
    send: (turn: Run) => setSent({ key, turn, runId: null }),
    /** The run it started is `runId`, which shows in its place once listed. */
    started: (runId: string) =>
      setSent((before) => before && { ...before, runId }),
    /** It did not start a run. */
    failed: () => setSent(null),
  };
}
