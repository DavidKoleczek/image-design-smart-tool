import type { CallToolResult } from "@modelcontextprotocol/client";

import { AppError } from "@/lib/errors";
import { app } from "@/lib/host";
import { answered, onceAnswered } from "@/lib/online";

// Deleting an image first stops a run working on it, which the server waits on for up to 15 seconds.
export const DELETE_TIMEOUT_MS = 30_000;
// A run starts in a process of its own, and with ChatGPT an agent starts in that, before the tool answers.
export const START_TIMEOUT_MS = 120_000;
// A window that asks the person for something stays open for as long as they take to answer it.
export const DIALOG_TIMEOUT_MS = 3_600_000;
// Longer than the Windows app gives the skills CLI to get ready, which can mean downloading Node.js first.
export const SKILL_TIMEOUT_MS = 6 * 60_000;

// What a call fails with when the app no longer shows the workspace the view does.
const WORKSPACE_LOST: ReadonlySet<string | null> = new Set([
  "workspace-changed",
  "no-workspace",
  "no-such-workspace",
]);

// The tools that change which images and folders there are, and where, and the listing, which names none: no such
// change holds these back.
const UNHELD = new Set([
  "list_images",
  "move_image",
  "copy_image",
  "upload_file",
  "import_image",
  "delete_image",
  "create_folder",
  "move_folder",
  "delete_folder",
]);

// What does as well late or twice: the reads, and the saves of what the person picked. These wait for a server that
// does not answer, while any other call fails.
const LATE = new Set([
  "list_images",
  "view_image",
  "read_image_activity",
  "list_image_methods",
  "read_reference_library",
  "list_reference_folder",
  "read_openai_key",
  "read_app_settings",
  "save_app_settings",
  "read_config",
  "update_config",
  "read_app_state",
  "save_app_state",
  "read_app_workspaces",
  "read_app_folders",
  "list_agent_providers",
  "list_image_providers",
]);

// The workspace the view shows, which every call names, so the server refuses one sent as the app switched rather
// than make it in the other workspace; null before one is picked.
let shown: string | null = null;
let lost: () => void = () => {};
let moving: Promise<void> | null = null;

/** Name `workspace` in every call from now on. */
export function showWorkspace(workspace: string | null) {
  shown = workspace;
}

/** Call `listener` whenever a call finds the app shows another workspace, none, or one whose folder is gone. */
export function onWorkspaceLost(listener: () => void) {
  lost = listener;
}

/**
 * Hold every other call back until `done`, while images or folders are being moved, made, or deleted. The view shows
 * such a change before the server has made it, so a call made meanwhile may name an image by where it is about to be.
 */
export function holdCalls(done: Promise<void>) {
  moving = done;
  void done.finally(() => {
    if (moving === done) {
      moving = null;
    }
  });
}

function textOf(result: CallToolResult): string {
  return result.content
    .flatMap((block) => (block.type === "text" ? [block.text] : []))
    .join("\n");
}

export async function call(
  name: string,
  args: Record<string, unknown>,
  timeout?: number,
): Promise<CallToolResult> {
  if (moving !== null && !UNHELD.has(name)) {
    await moving;
  }
  // Made once, so one that waits is not sent for a workspace shown since.
  const request = {
    name,
    arguments: shown === null ? args : { ...args, workspace: shown },
  };
  const send = () =>
    answered(app.callServerTool(request, timeout ? { timeout } : undefined));
  const result = await (LATE.has(name) ? onceAnswered(send) : send());
  if (result.isError) {
    const failure = result.structuredContent as
      { reason?: string | null; image?: string | null } | undefined;
    if (WORKSPACE_LOST.has(failure?.reason ?? null)) {
      lost();
    }
    throw new AppError(
      textOf(result) || `\`${name}\` failed.`,
      failure?.reason ?? null,
      failure?.image ?? null,
    );
  }
  return result;
}

export async function structuredFrom(
  name: string,
  args: Record<string, unknown>,
  timeout?: number,
): Promise<Record<string, unknown>> {
  const result = await call(name, args, timeout);
  if (!result.structuredContent) {
    throw new AppError(
      `\`${name}\` returned nothing. Check that the server is Image Design.`,
    );
  }
  return result.structuredContent as Record<string, unknown>;
}

export async function readBlobResource(
  uri: string,
  fallbackMime: string,
): Promise<string> {
  const result = await onceAnswered(() =>
    answered(app.readServerResource({ uri })),
  );
  const content = result.contents[0];
  if (!content || !("blob" in content)) {
    throw new AppError(`${uri} came back without its file.`);
  }
  return `data:${content.mimeType ?? fallbackMime};base64,${content.blob}`;
}
