import { SKILL_TIMEOUT_MS, structuredFrom } from "@/api/client";
import type { SkillAgents, SkillMode, WindowsApp } from "@/api/types";

/** The Windows app, or null when the server was started any other way. */
export async function readWindowsApp(): Promise<WindowsApp | null> {
  const structured = await structuredFrom("read_windows_app", {});
  return (structured.windows_app as WindowsApp | null) ?? null;
}

/** Change the Windows app's settings that are given, leaving the others. */
export async function changeWindowsApp(changes: {
  start_at_sign_in?: boolean;
}): Promise<WindowsApp> {
  return (await structuredFrom("change_windows_app", changes)) as WindowsApp;
}

/** Have the Windows app look for a newer version now. */
export async function checkForUpdate(): Promise<WindowsApp> {
  return (await structuredFrom("check_for_update", {})) as WindowsApp;
}

/** Ends the server once the newer version is downloaded, and starts the new one on the same port. */
export async function installUpdate(): Promise<WindowsApp> {
  return (await structuredFrom("install_update", {})) as WindowsApp;
}

/** Ends the server, installs the tool again with the agent provider in a window of its own, and starts it again. */
export async function installAgentProvider(
  agentProvider: string,
): Promise<WindowsApp> {
  return (await structuredFrom("install_agent_provider", {
    agent_provider: agentProvider,
  })) as WindowsApp;
}

/** The first time, the Windows app gets the skills CLI ready first, which can take minutes. */
export async function listSkillAgents(): Promise<SkillAgents> {
  return (await structuredFrom(
    "list_skill_agents",
    {},
    SKILL_TIMEOUT_MS,
  )) as SkillAgents;
}

/** Install the skill in the shared folder and for these agents, and take it from the others. */
export async function installSkill(
  agents: string[],
  mode: SkillMode,
): Promise<WindowsApp> {
  return (await structuredFrom(
    "install_skill",
    { agents, mode },
    SKILL_TIMEOUT_MS,
  )) as WindowsApp;
}

export async function removeSkill(): Promise<WindowsApp> {
  return (await structuredFrom(
    "remove_skill",
    {},
    SKILL_TIMEOUT_MS,
  )) as WindowsApp;
}
