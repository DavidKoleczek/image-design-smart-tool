# Windows app

`ImageDesignSetup.exe` installs the tool on Windows and adds an app that serves the [app](features/app.md) from the tray and opens it in the browser. Everything is installed for the current user only, so Windows does not ask for an administrator.

## Install

Download [ImageDesignSetup.exe](https://github.com/DavidKoleczek/image-design-smart-tool/releases/latest/download/ImageDesignSetup.exe) and open it. The exe is not signed, so Windows warns about it first: choose More info, then Run anyway.

Setup asks for:

- First workspace: the folder your images are made in, `Documents\Image Design` to begin with. Browse picks one that exists already. Leave it empty to pick one in the app. Not asked when the app has workspaces from before, which uninstalling keeps.
- Agent providers: Codex, Claude, or both (both on by default). Each comes with its own runtime, so the Codex CLI and Claude Code do not need to be installed separately. The other can be installed later from the app's settings.
- Desktop shortcut and Start menu shortcut: on by default.
- Start when I sign in: off by default.
- Agent Skill: on by default. Lists the agents the [skills CLI](https://github.com/vercel-labs/skills) knows, with those detected on this computer ticked. The skill goes in `~\.agents\skills`, and each ticked agent with its own folder gets a symlink or copy.

Then it installs:

1. uv, when missing, with [Astral's install script](https://docs.astral.sh/uv/getting-started/installation/), adding it to `PATH`.
1. The tool with `uv tool install`, the chosen agent providers, and the `openai` extra. `image-design` is on `PATH` and replaces any manual install.
1. The first workspace, the Agent Skill, the shortcuts, and the entry in Windows' installed apps.

Last, setup checks whether each agent provider is signed in and whether the OpenAI API key is set. How to sign in opens the [Installation](../README.md#installation) steps, and Check again rechecks once you have signed in. Both agent providers keep their sign-ins in your user folder, so existing Codex or Claude Code sign-ins work automatically. The OpenAI key can be added in the app's settings (saved in Windows Credential Manager) or read from `OPENAI_API_KEY`.

The skills CLI runs on the installed Node.js when it is new enough. Otherwise Node.js is downloaded from nodejs.org, verified against the SHA-256 built into the exe, and removed once the skill is installed.

Opening the exe again shows what is installed and reinstalls with whatever is chosen then.

## While the tool is in use

The tool cannot be replaced or removed while something runs from it: an active image run, an agent session's `image-design mcp`, or a command in a terminal. Setup and updates check first and list what is running. Wait continues automatically once they end, Stop them and continue ends them, and Back leaves everything unchanged. Uninstall asks whether to stop them.

## Tray

Opening Image Design serves the app in the background, opens it in the browser, and puts its icon in the tray. Opening it again only opens the browser. Closing the browser tab does not stop it.

It is served at `http://127.0.0.1:8789`. When another program holds that port, a free one is chosen and remembered. The first time, it opens on the workspace setup created, and after that on the one opened last, as `image-design app` does.

Clicking the icon opens the app in the browser. Its menu has:

- Open
- Start when I sign in: starts it with Windows without opening the browser.
- Check for updates
- Quit: stops serving the app. Detached runs started from it continue.

The app's settings menu also shows the version and available updates, Start when I sign in, the agents the Agent Skill is installed for, and Install beside an agent provider that is not installed. These appear only when the app was started from the tray. Installing a provider opens a setup window and restarts the app; the browser page reloads automatically once the app is back.

## Updates

The app checks GitHub for the latest release when it starts and once a day, sending only its own name and version. When a newer release exists, nothing pops up: the tray icon gets a dot, and the tray menu and app settings offer the update.

Updating downloads the new `ImageDesignSetup.exe`, verifies it against the SHA-256 GitHub publishes for it, and runs it over the existing install, updating the tool and the skill and restarting the app.

The tool's version comes with the app, so `uv tool upgrade` finds nothing to upgrade.

## Files and registry

Files:

- `%LOCALAPPDATA%\Programs\Image Design\ImageDesign.exe`: the app, which is the same exe as setup.
- `%LOCALAPPDATA%\Image Design`: the tool's wheel, downloaded updates, the setup window's browser data, and where the skill went.
- `%APPDATA%\image-design\windows-app.json`: the app's port, beside the tool's own settings and workspaces.
- Desktop and Start menu shortcuts.
- The tool under uv's tools directory (uv fetches Python if needed).
- The Agent Skill in `~\.agents\skills\image-design`, linked or copied into the chosen agents' folders.

Registry, all under `HKEY_CURRENT_USER`:

- Key `Software\Microsoft\Windows\CurrentVersion\Uninstall\ImageDesign`: lists it in Windows' installed apps.
- Value `ImageDesign` in `Software\Microsoft\Windows\CurrentVersion\Run`: present only while Start when I sign in is on.

uv adds its folders to `PATH`.

## Uninstall

Uninstall Image Design from Windows' installed apps. That removes the app, the tool, the Agent Skill, the shortcuts, and the registry entries.

It keeps your workspaces and their images, everything in `%APPDATA%\image-design` and `%LOCALAPPDATA%\image-design`, agent provider sign-ins, the OpenAI API key in Windows Credential Manager, and uv with its Python.

## Command line

```text
ImageDesignSetup.exe --install [--workspace <folder>] [--agent-provider codex|claude]... [--desktop-shortcut]
                               [--start-menu-shortcut] [--start-at-sign-in]
ImageDesignSetup.exe --uninstall [--quiet]
```

- `--install`: Installs non-interactively with the options given; unnamed shortcuts are not created. Both agent providers are installed unless `--agent-provider` names specific ones. `--workspace` sets the first workspace only when the app has none yet. The Agent Skill is updated where already installed and not installed otherwise. Prints whether each agent provider is signed in and whether the OpenAI API key is set.
- `--uninstall`: Prompts before stopping running processes unless `--quiet` is passed.
- `--install` and `--uninstall --quiet` fail while something runs from the tool and list what is running.

In PowerShell, add `| Out-Host` to wait for the exe and see what it prints.
