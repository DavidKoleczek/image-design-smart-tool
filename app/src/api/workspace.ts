import { DIALOG_TIMEOUT_MS, call, structuredFrom } from "@/api/client";
import type {
  AppFolders,
  AppSettings,
  AppState,
  AppWorkspaces,
  ImageDesignConfig,
} from "@/api/types";

/** How the person set up the app, the same in every workspace. */
export async function readAppSettings(): Promise<AppSettings> {
  return (await structuredFrom("read_app_settings", {})) as AppSettings;
}

/** Keep the app's settings for the person, replacing the ones kept before. */
export async function saveAppSettings(
  settings: AppSettings,
): Promise<AppSettings> {
  return (await structuredFrom("save_app_settings", {
    settings,
  })) as AppSettings;
}

/** The person's defaults for the tool. */
export async function readConfig(): Promise<ImageDesignConfig> {
  return (await structuredFrom("read_config", {})) as ImageDesignConfig;
}

/** Change the person's defaults for the tool, and get them all back as kept. */
export async function updateConfig(
  config: ImageDesignConfig,
): Promise<ImageDesignConfig> {
  return (await structuredFrom("update_config", config)) as ImageDesignConfig;
}

/** What the person last picked in the app for the images in its workspace. */
export async function readAppState(): Promise<AppState> {
  return (await structuredFrom("read_app_state", {})) as AppState;
}

/** Keep what the person picked for the images in the app's workspace, replacing what was kept before. */
export async function saveAppState(state: AppState): Promise<AppState> {
  return (await structuredFrom("save_app_state", { state })) as AppState;
}

/** The workspace the app shows, and those opened in it, newest first. */
export async function readAppWorkspaces(): Promise<AppWorkspaces> {
  return (await structuredFrom("read_app_workspaces", {})) as AppWorkspaces;
}

/** Show the images in the workspace at `path`, keeping it as the one opened last. */
export async function openAppWorkspace(path: string): Promise<AppWorkspaces> {
  return (await structuredFrom("open_app_workspace", {
    path,
  })) as AppWorkspaces;
}

/**
 * Ask the person for a workspace in their folder dialog, or with `isNew` for a new one, whose folder they pick or make
 * there; null if they cancel.
 */
export async function chooseAppWorkspace(
  isNew: boolean,
): Promise<string | null> {
  const structured = await structuredFrom(
    "choose_app_workspace",
    { new: isNew },
    DIALOG_TIMEOUT_MS,
  );
  return (structured.path as string | null) ?? null;
}

/** Drop the workspace at `path` from those offered, leaving its folder as it is. */
export async function forgetAppWorkspace(path: string): Promise<AppWorkspaces> {
  return (await structuredFrom("forget_app_workspace", {
    path,
  })) as AppWorkspaces;
}

/** Where the app keeps what it remembers. */
export async function readAppFolders(): Promise<AppFolders> {
  return (await structuredFrom("read_app_folders", {})) as AppFolders;
}

/** Open the folder of the person's settings in their file manager. */
export async function openAppFolder(folder: "settings"): Promise<void> {
  await call("open_app_folder", { folder });
}
