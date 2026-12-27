# Storage

Every file and directory Image Design reads or writes on disk, grouped by location.

## Workspace images and data

Inside each workspace `<workspace>/.image-design/`:

- Image files and folders sit directly under `.image-design/`.
- `.agents/` holds tool metadata and state, created on first write.
- `.agents/.gitignore` ignores everything in `.agents/` except each image's `image.json`, `image.py`, and `image.py.lock`.

### Per-image data (`.agents/images/<id>/`)

Each image tracked by the tool gets a directory keyed by its stable UUID `<id>`, so renaming or moving the image does not move its data folder:

- `image.json`: Image record (`id`, `name`, `created`, and SVG budgets when drawn). Tracked by git.
- `image.py` and `image.py.lock`: For drawn SVGs, the Python script that builds the SVG and its uv lockfile. Tracked by git.
- `versions.json`: Index of every saved version (`id`, `file`, dimensions, frames, `sha256`, `method`, `run_id`, `created`, `script`, `drafts`) and which version is `current`.
- `versions/`: Saved version files (`v1.png`, `v2.png`, and so on) plus per-version script copies (`v1.py`, `v1.py.lock`) for drawn SVGs.
- `runs.json`: History of generation and SVG drawing runs on the image.
- `designs.json`: History of `design-image` agent runs on the image.
- `links.jsonl`: References to generation runs the image's agent made on other images, included when reading this image's activity.
- `runs/<run_id>/`: Per-run directory holding `events.jsonl`, `inputs/` (copies of references, marks, masks, or source frames), `previews/`, steering/cancel signal files, `draft.<ext>` for draft runs, and `process.log` for detached runs.
- `work/`: Working directory where an SVG drawing agent builds and checks `image.py`.
- `sessions/`: Saved agent session transcripts for resuming `design-image` or `draw-svg-image` conversations.

### Workspace locks, app state, and ElevenLabs flows

- `.agents/locks/`: Exclusive lock files preventing concurrent version-making runs on the same image, coordinating `runs.json` updates, and serializing ElevenLabs flow updates. Stale locks from exited processes are reclaimed automatically.
- `.agents/app/app.json`: Per-workspace app UI state (active creation method, last request/SVG/design picks, collapsed folders, pinned references and folders, open tabs, and last shown image).
- `.agents/app/used.json`: Up to 50 most recently used reference images in the workspace (newest first).
- `.agents/app/pins/`: Copies of dropped or pasted images pinned in the app. Removed automatically once unpinned.
- `.agents/elevenlabs/flows.json`: ElevenLabs flows created for the workspace, per-image node mappings (`flow_id`, `node_id`, `sources`), and last-read account credits.

## User config directory

Stored in the `image-design` subfolder of the platform config directory:

- Windows: `%APPDATA%\image-design`
- macOS: `~/Library/Application Support/image-design`
- Linux: `$XDG_CONFIG_HOME/image-design` or `~/.config/image-design`

Files:

- `config.json`: Global tool defaults (`design_image_models` priority order).
- `app-settings.json`: Global app UI settings shared across workspaces (theme, `images_view`, `images_sort`, `advanced`, pane layouts, and resized dialog dimensions).
- `app-workspaces.json`: Up to 20 most recently opened workspaces (newest first), shared across app instances.
- `windows-app.json`: The [Windows app](07-windows-app.md)'s remembered port.

## Platform credential store

When saved through `save_openai_api_key` or the app's Settings menu, the OpenAI API key is stored in the operating system's credential store rather than in any file:

- Windows: Windows Credential Manager
- macOS: macOS Keychain
- Linux: Secret Service

## User state directory

Stored in the `image-design` subfolder of the platform state directory:

- Windows: `%LOCALAPPDATA%\image-design`
- macOS: `~/Library/Application Support/image-design`
- Linux: `$XDG_STATE_HOME/image-design` or `~/.local/state/image-design`

Subdirectories (content-addressed or runtime-managed):

- `bin/`: Launcher wrappers exposing this installation's `image-design` CLI on an agent's `PATH`.
- `skills/`: Rendered `image-design` tool skill passed to agents.
- `claude/`: Scratch working directory, local Claude skills plugins (`plugins/`), and ElevenLabs MCP server registration for the `claude` provider.
- `codex/`: Scratch working directory for `codex` runs that do not operate in a workspace (such as `generate-chatgpt-image`).

## Temporary directory

Created inside the system temporary folder; entries older than 24 hours are cleaned up the next time an app instance starts, and unclaimed uploads from an app instance are cleared on `AppServer.close()`:

- `image-design-uploads/`: Chunked uploads of dropped/pasted references, imported image files, painted masks, and extracted animation frames waiting for a request.
