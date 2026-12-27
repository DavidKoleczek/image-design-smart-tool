import type { SkillMode, WindowsApp } from "@/api/types";
import {
  changeWindowsApp,
  checkForUpdate,
  installAgentProvider,
  installSkill,
  installUpdate,
  readWindowsApp,
  removeSkill,
} from "@/api/windowsApp";
import { isUnreachable } from "@/lib/online";
import { reloadOnceRestarted } from "@/lib/restart";
import { createStore } from "@/lib/store";

const WHILE_UPDATING_MS = 2000;

// Null when the server was started any other way than by the Windows app, as by an agent session.
const windowsAppStore = createStore<WindowsApp | null>(null);
// The agent provider being installed, which ends this server and starts it again.
const installingStore = createStore<string | null>(null);
let timer: ReturnType<typeof setTimeout> | null = null;

function show(next: WindowsApp | null) {
  windowsAppStore.set(next);
  // An update that fails leaves this server running, which is only learned by asking again.
  if (next?.updating && timer === null) {
    timer = setTimeout(() => {
      timer = null;
      void refreshWindowsApp();
    }, WHILE_UPDATING_MS);
  }
}

/** Reads what the Windows app is like, before the app is first drawn. */
export async function loadWindowsApp() {
  await refreshWindowsApp();
  // It looks for a newer version once a day, which a page left open hears of when it is come back to.
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && windowsAppStore.get()) {
      void refreshWindowsApp();
    }
  });
}

/** Reads it again, as it changes from its own menu too. What can't be read leaves it as it was. */
export async function refreshWindowsApp() {
  try {
    show(await readWindowsApp());
  } catch {
    show(windowsAppStore.get());
  }
}

export async function setStartAtSignIn(on: boolean) {
  show(await changeWindowsApp({ start_at_sign_in: on }));
}

export async function lookForUpdate() {
  show(await checkForUpdate());
}

/** Waits on a call that has the server end. No answer to it is the server having ended, which is not a failure. */
async function ending(asked: Promise<WindowsApp>) {
  reloadOnceRestarted();
  try {
    show(await asked);
  } catch (cause) {
    if (!isUnreachable(cause)) {
      throw cause;
    }
  }
}

/** Install the newer version, which ends this server and starts its own. */
export function update(): Promise<void> {
  return ending(installUpdate());
}

/** The tool is installed again with it, which ends this server and starts it again, as an update does. */
export async function addAgentProvider(agentProvider: string) {
  installingStore.set(agentProvider);
  try {
    await ending(installAgentProvider(agentProvider));
  } catch (cause) {
    installingStore.set(null);
    throw cause;
  }
}

export async function setSkill(agents: string[], mode: SkillMode) {
  show(await installSkill(agents, mode));
}

export async function dropSkill() {
  show(await removeSkill());
}

/** The Windows app, when it is what started the server, rerendering when it changes. */
export function useWindowsApp(): WindowsApp | null {
  return windowsAppStore.useValue();
}

/** The agent provider the Windows app is installing. */
export function useInstalling(): string | null {
  return installingStore.useValue();
}
