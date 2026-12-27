import { DIALOG_TIMEOUT_MS, structuredFrom } from "@/api/client";
import type {
  AgentProviderStatus,
  ImageProviderStatus,
  OpenAIKeyStatus,
} from "@/api/types";
import { AppError } from "@/lib/errors";

export async function readOpenAIKey(): Promise<OpenAIKeyStatus> {
  return (await structuredFrom("read_openai_key", {})) as OpenAIKeyStatus;
}

/**
 * Have the person type their key into a window on the machine the server runs on, which saves it there. It answers
 * once they have, with whether they entered one.
 */
export async function enterOpenAIKey(): Promise<
  OpenAIKeyStatus & { entered: boolean }
> {
  return (await structuredFrom(
    "enter_openai_key",
    {},
    DIALOG_TIMEOUT_MS,
  )) as OpenAIKeyStatus & { entered: boolean };
}

/** Forget the saved key. */
export async function clearOpenAIKey(): Promise<OpenAIKeyStatus> {
  return (await structuredFrom("clear_openai_key", {})) as OpenAIKeyStatus;
}

/** Each agent provider, whether it is installed, and whether and how it is signed in. */
export async function listAgentProviders(): Promise<AgentProviderStatus[]> {
  const structured = await structuredFrom("list_agent_providers", {});
  if (!Array.isArray(structured.agent_providers)) {
    throw new AppError(
      "`list_agent_providers` returned no agent providers. Check that the server is this version of Image Design.",
    );
  }
  return structured.agent_providers as AgentProviderStatus[];
}

/** Each image provider, and whether an image can be made there. It asks the agents' runtimes, so it takes seconds. */
export async function listImageProviders(): Promise<ImageProviderStatus[]> {
  const listed = await structuredFrom("list_image_providers", {});
  return listed.image_providers as ImageProviderStatus[];
}

/** Have the person sign in to ElevenLabs, in a window on the machine the server runs on. It answers once they have. */
export async function signInElevenLabs(): Promise<ImageProviderStatus[]> {
  const listed = await structuredFrom(
    "sign_in_elevenlabs",
    {},
    DIALOG_TIMEOUT_MS,
  );
  return listed.image_providers as ImageProviderStatus[];
}
