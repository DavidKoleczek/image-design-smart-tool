# App

The Image Design app provides a workspace explorer, an interactive canvas with markup and mask tools, version comparison, animation frame playback, a reference library, and request panes for agent-driven and direct generation. Its interface is built as an [MCP App](https://github.com/modelcontextprotocol/ext-apps): a single compiled HTML view that communicates exclusively with its host over MCP.

## Serving modes

- Browser host (`image-design app` or `app_server().open()`): Serves a browser page on `127.0.0.1` (choosing a free port when omitted) that talks to the server at `/mcp` and embeds the view behind a sandbox proxy on a second port, providing a separate origin as required by the MCP Apps specification.
- MCP App over stdio (`image-design mcp` or `run_stdio()`): Exposes the MCP server on stdin and stdout for MCP clients. Hosts that render MCP Apps display the view inline; other hosts can call `open_app` to launch the browser host and receive its URL.
- Windows app: Serves the browser host from the system tray. See [Windows app](../07-windows-app.md).
- Multiple transports can share one `AppServer` instance and state.
- If the server stops temporarily, an open browser page displays a disconnected notice, keeps in-progress UI state, reconnects automatically once a server answers on the same port, and reloads if the server is a different version of the tool.

## Workspaces and tabs

- Started without `--workspace`, the browser app reopens the most recently opened workspace that still exists, or prompts to pick one. `image-design mcp` defaults to the current working directory.
- Switching workspaces updates the shared recent list (up to 20 entries) without writing anything into the opened folder.
- Native file, folder, and save dialogs use Tk in the Python runtime running the app. When Tk is unavailable, errors name the equivalent CLI command or drag-and-drop alternative.
- Images open in tabs, with a preview tab replaced by the next image opened until you work in it. The last shown image is remembered and reopened next time.

## Canvas, markup, masks, versions, and animations

- Pan, zoom, and fit images on the canvas, or compare the current image side by side with an earlier version.
- Draw markup shapes (circle, box, arrow, or multi-stroke sketch) with optional notes and numbered badges to direct edits, or paint and erase a mask for OpenAI API edits.
- Browse and restore saved versions, and inspect live run activity and in-progress streaming previews.
- Play, pause, and step frame by frame through animated `.gif` images, and send a specific frame to an edit or as a reference.
- Export drawn SVGs to `.png`, `.jpg`, or `.webp` at any scale via the platform save dialog.

## Requests and references

- Switch between agent-driven design (`design-image`), direct image providers (`generate-openai-image`, `generate-chatgpt-image`, `generate-elevenlabs-image`), and SVG drawing (`draw-svg-image`).
- Inspect the exact prompt, ordered image inputs, and provider parameters before sending a direct call via request preview.
- Requests started from the app run detached (`detach=True`, `origin="app"`) so generation and agents continue even if the browser tab or app closes.
- Attach references from workspace images, specific saved versions or animation frames, up to 50 recently used references, pinned files, pinned folders (set to list files inline with pagination or open a file dialog), native file dialogs, or drag-and-drop and clipboard paste.

## Keyboard shortcuts

Shortcuts act when focus is outside text inputs and dialogs:

- `1`, `2`: Switch between Markup and Mask modes.
- `V`, `H`: Select or pan tool.
- `O`, `R`, `A`, `P`: Circle, box, arrow, or sketch mark tool.
- `B`, `E`: Paint or erase mask tool.
- `Del`: Delete the selected mark, or the selected images and folders.
- `F2`: Rename the selected image or folder.
- `Ctrl+A`, `Ctrl+X`, `Ctrl+C`, `Ctrl+V`: Select all, cut, copy, or paste images and folders.
- `+`, `-`, `F`: Zoom in, zoom out, or fit canvas.
- `C`: Compare with the previous version.
- `Space`, `,`, `.`: Play or pause an animation; step to the previous or next frame.
- `/`: Search images.
- `[`, `]`: Toggle the Your images pane or Request pane.
- `N`: Start a new image.
- `Ctrl+Enter`: Send the current generation or design request.
- `?`: Open the keyboard shortcuts list.
- `Esc`: Close the active dialog or selection.

## Settings and state

Theme (`system`, `light`, `dark`), explorer view (`details` or `grid`), sort order (`name` or `latest`), advanced options visibility, pane layouts, and resized dialog dimensions are saved globally per user. Per-workspace UI state (creation method, last request options, collapsed folders, pins, pinned folders, open tabs, and last shown image) is stored inside `.image-design/.agents/app/`.

See [MCP App reference](../05-mcp-app.md) and [Storage](../06-storage.md).

## Python API

In `image_design.lib`:

```python
def app_server(workspace: Path | None = None) -> AppServer: ...
def app_view() -> str: ...


class AppServer:
    server: Server
    workspace: Path | None

    def open(self, port: int | None = None) -> App: ...
    def show(self, name: str) -> str: ...
    def close(self) -> None: ...
```

- `app_server` returns an `AppServer` whose `server` is a low-level MCP SDK `Server`. When `workspace` is omitted, it defaults to the last opened workspace that still exists, or `None` until picked in the app. `open(port)` starts the browser host and sandbox proxy on `127.0.0.1` in daemon threads (choosing a free port when `port` is `None`) or returns the already-open `App` with `App.url`; raises `ImageDesignError` if `port` is in use. `show(name)` brings an image into view (switching an open app or setting what it opens on). `close()` stops serving and clears unclaimed uploads.
- `app_view` returns the compiled HTML for the `ui://image-design/app` MCP App resource. Raises `ImageDesignError` naming the build command if the view is not compiled.

In `image_design.adapters.mcp`:

```python
def run_stdio(workspace: Path | None = None) -> None: ...
```

Runs `app_server(workspace).server` over stdio until the client disconnects, stopping any browser host opened via `open_app`. Defaults `workspace` to the current working directory.

## CLI

See [CLI overview](../04-cli.md) for shared conventions and exit codes.

### `app`

Serves the app in a browser page on `127.0.0.1`, prints its URL, and runs until `Ctrl+C` (exits `0`). Can be started from any directory.

```bash
image-design app [--port <n>] [--workspace <dir>] [--name <image>]
```

- `--port`: Port to bind; selects a free port when omitted. Exits `1` if the port is in use.
- `--workspace`: Workspace to open; defaults to the last opened workspace.
- `--name`: Image path in `.image-design/` to open on. Exits `1` (`no-workspace`) if no workspace is selected or remembered.

### `mcp`

Runs the app's MCP server over stdio until the client disconnects. Prints nothing to stdout except MCP protocol messages.

```bash
image-design mcp [--workspace <dir>]
```

- `--workspace`: Workspace to show; defaults to the current working directory.
