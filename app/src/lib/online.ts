import { useSyncExternalStore } from "react";

import { AppError } from "@/lib/errors";
import { app } from "@/lib/host";

/** What a call fails with when the server does not answer. */
const UNREACHABLE = "unreachable";
// How often the server is asked whether it answers again, while it does not.
const RECONNECT_EVERY_MS = 2000;
// What it is asked, which it answers whatever workspace is shown, and which changes nothing.
const QUESTION = { name: "read_app_workspaces", arguments: {} };

const listeners = new Set<() => void>();
let online = true;
// The question on its way, which every call that fails meanwhile goes by.
let asking: Promise<boolean> | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;

/** Calls `listener` each time the server stops answering or answers again. */
function onOnlineChange(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Find whether the server answers, and while it does not, go on asking until it does. */
function ask(): Promise<boolean> {
  clearTimeout(timer);
  asking ??= app
    .callServerTool(QUESTION)
    .then(
      () => true,
      () => false,
    )
    .then((answers) => {
      asking = null;
      if (!answers) {
        timer = setTimeout(() => void ask(), RECONNECT_EVERY_MS);
      }
      if (answers !== online) {
        online = answers;
        for (const listener of listeners) {
          listener();
        }
      }
      return answers;
    });
  return asking;
}

function noAnswer(): AppError {
  return new AppError("Image Design's server gave no answer.", UNREACHABLE);
}

/** Whether a call failed because the server does not answer. */
export function isUnreachable(cause: unknown): boolean {
  return cause instanceof AppError && cause.reason === UNREACHABLE;
}

/** What `call` answers. When it fails because the server does not answer any more, `isUnreachable` says so. */
export async function answered<Answer>(call: Promise<Answer>): Promise<Answer> {
  try {
    return await call;
  } catch (cause) {
    throw (await ask()) ? cause : noAnswer();
  }
}

/** Resolves once the server is known to answer, or not to. */
export function until(answers: boolean): Promise<void> {
  return new Promise((resolve) => {
    if (online === answers) {
      resolve();
      return;
    }
    const stop = onOnlineChange(() => {
      stop();
      resolve();
    });
  });
}

/**
 * What `send` answers, for what does as well late or twice: while the server does not answer it waits, and is sent
 * again once the server does.
 */
export async function onceAnswered<Answer>(
  send: () => Promise<Answer>,
): Promise<Answer> {
  for (;;) {
    try {
      return await send();
    } catch (cause) {
      if (!isUnreachable(cause)) {
        throw cause;
      }
      await until(true);
    }
  }
}

/**
 * What `work` comes to, failing rather than waiting once the server does not answer, for what the person asked for
 * now: a request sent whenever the server is back would come as a surprise, and may cost money.
 */
export async function whileAnswered<Result>(
  work: Promise<Result>,
): Promise<Result> {
  let stop = () => {};
  const stopped = new Promise<never>((_, reject) => {
    const check = () => {
      if (!online) {
        reject(noAnswer());
      }
    };
    stop = onOnlineChange(check);
    check();
  });
  try {
    return await Promise.race([work, stopped]);
  } finally {
    stop();
  }
}

/** Whether the server answers. */
export function useOnline(): boolean {
  return useSyncExternalStore(onOnlineChange, () => online);
}
