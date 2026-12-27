# MCP App reference

The app's MCP server (`app_server().server` and `image-design mcp`) exposes one tool for AI agents, a suite of app-only tools for the embedded view, and image, frame, preview, and reference resources.

## Agent tool

- `open_app(workspace=None, name=None)`: Starts or reuses the browser host page and returns its URL. When `workspace` is provided and can be listed, switches the app to it. When `name` is provided, brings that image up in the app as `AppServer.show` does. If the client does not embed MCP Apps and supports URL elicitation, the server asks the client once per session to open the URL. The result states which workspace is shown (or that none is selected) and includes the `--workspace` flag for CLI commands when it differs from the server's working directory.

## View-only tools

View tools, the `ui://image-design/app` view resource, and all image and reference resource templates are listed only to hosts that advertise MCP Apps support, and are marked for app-only invocation.

### Workspace scoping and errors

Every workspace-scoped view tool accepts `workspace` (the workspace the view currently displays) and runs against that workspace until completion, so a concurrent switch does not redirect it.

Common error reasons returned in structured error content (`{"reason": ..., "image": ...}`):

- `workspace-changed`: The call named a workspace the app no longer shows.
- `no-workspace`: No workspace has been selected yet.
- `no-such-workspace`: The workspace folder no longer exists (it is not recreated).
- `no-such-tool`: Unknown tool name.
- `dialog-open`: Another native file, folder, save, key, or sign-in dialog is already open.

Workspace tools, `upload_file`, `list_image_methods`, settings/config/folder tools, OpenAI key tools, provider tools, and Windows app tools are workspace-independent and never fail for workspace state.

### Workspace management

- `read_app_workspaces()`: Returns the active workspace (or `null`) and recently opened workspaces (newest first, up to 20), each with whether the folder is `missing`.
- `open_app_workspace(path)`: Switches the app to `path` (or its parent if `path` is `.image-design`), records it as most recently opened, and returns the workspace listing. Writes nothing inside the workspace.
- `choose_app_workspace(new=False)`: Opens the platform folder dialog (requires Tk). With `new=True`, creates the chosen folder if absent. When dialogs cannot open, the error names `image-design app --workspace <folder>`.
- `forget_app_workspace(path)`: Removes a workspace from the recent list without modifying files on disk.

### Images, folders, versions, and activity

- `list_images()`: Runs `relink_images` automatically when missing images and unlinked files are present, then returns `AppImages` (the workspace listing plus `shown` and `likely` relink candidates).
- `show_image(name)`: Records `name` as the image the app showed last.
- `view_image(name, version=None)`: Calls library `view_image` to return versions and frame metadata.
- `move_image(name, new_name, numbered=False)`, `copy_image(name, new_name, numbered=False)`, `delete_image(name)`, `create_folder(name, numbered=False)`, `move_folder(name, new_name, numbered=False)`, `delete_folder(name)`: Call the matching library functions. Moving an image or folder updates `shown`, open tabs, pins, and used references.
- `import_image(upload, folder=None, numbered=False)`: Imports a completed upload into the workspace and clears the upload.
- `choose_image_files(folder=None)`, `choose_image_folder(folder=None)`: Open the platform file or folder dialog and import the selection with `import_images`.
- `relink_image(name)`: Confirms one `likely` relink candidate and updates app references to its new path.
- `restore_image_version(name, version)`: Calls library `restore_image_version`.
- `read_image_activity(name, after=None)`: Calls library `read_image_activity`.
- `show_in_file_manager(name=None)`: Opens `.image-design/`, a folder, or selects an image in the OS file manager.

### Generation, design, SVG drawing, preview, steering, and export

- `list_image_methods()`: Calls library `list_image_methods`.
- `generate_openai_image(...)`, `generate_chatgpt_image(...)`, `generate_elevenlabs_image(...)`: Start a detached run (`detach=True`, `origin="app"`) and return `{"name", "run_id", "references"}`. Each reference is either `{"path", "frame"?}` (an image offered by the app, optionally extracting a single animation frame) or `{"upload"}` (a completed upload). Masks are passed as an upload ID. Taken uploads are cleared once the run starts, and used references are recorded.
- `preview_openai_image_request(...)`, `preview_chatgpt_image_request(...)`, `preview_elevenlabs_image_request(...)`: Accept the same arguments and return `ImageRequestPreview` without sending anything or clearing state.
- `draw_svg_image(...)`, `design_image(...)`: Start a detached agent run (`detach=True`, `origin="app"`) and return `{"name", "run_id", "references"}`.
- `steer_svg_image(name, message, references=[], marks=[])`, `steer_image(name, message, references=[], marks=[])`: Deliver a steering message with optional references and marks to the running agent and clear taken uploads.
- `export_svg_image(name, format, scale=1, version=None)`: Opens the platform save dialog and renders the SVG (or one of its versions) to `.png`, `.jpg`, or `.webp`. Returns `{"path": ...}` or `null` if cancelled.
- `cancel_image(name)`: Calls library `cancel_image`.

### Uploads and reference library

- `upload_file(upload, name, offset, data)`: Writes a base64 chunk of a dropped, pasted, or painted file (up to 64 MiB) under a view-generated 16 to 64 lowercase hex ID.
- `read_reference_library()`: Returns `pinned` files and `used` references (up to 50 most recent in the workspace, deduplicated by name and size). Version files are labeled with image stem and version ID.
- `list_reference_folder(path, after=None)`: Paginates images in a folder pinned with `shows="files"` and its subfolders in natural name order, skipping hidden entries and folder symlinks or junctions. Each page stops at 500 images or 1,000 folders visited and returns `after` for the next page.
- `choose_reference_files(folder=None)`, `choose_reference_folder()`: Open the platform file or folder dialog. Selected files become authorized references for the session.
- `keep_reference(upload)`: Copies an upload into `.agents/app/pins/` so a dropped or pasted image can be pinned. Unused copies are removed when state is saved without them in `pins`.

### Settings, config, keys, and providers

- `read_app_settings()`, `save_app_settings(settings)`: Read or replace global `app-settings.json` (`theme`, `images_view`, `images_sort`, `advanced`, `wide`, `medium`, `dialogs`).
- `read_app_state()`, `save_app_state(state)`: Read or replace workspace `.agents/app/app.json` (`method`, `request`, `svg`, `design`, `closed_folders`, `pins`, `folders`, `tabs`, `shown`). Saving preserves server-managed `shown` and cleans up unpinned copies in `app/pins/`.
- `read_config()`, `update_config(design_image_models=None)`: Read or update global `config.json`.
- `read_app_folders()`, `open_app_folder(folder="settings")`: Report or open the per-user settings directory in the OS file manager.
- `read_openai_key()`, `enter_openai_key()`, `clear_openai_key()`: Manage the OpenAI API key through the library without ever passing the key over MCP. `enter_openai_key` prompts locally on the server machine.
- `list_agent_providers()`, `list_image_providers()`: Call the matching library functions.
- `sign_in_elevenlabs()`: Opens a terminal window on the server machine (Windows only; elsewhere fails with the CLI command) to sign in to ElevenLabs and returns updated `ImageProviders`.

### Windows app

These bridge to the [Windows app](07-windows-app.md) that launched the server. All except `read_windows_app` fail with `no-windows-app` when started another way.

- `read_windows_app()`: Returns `{"windows_app": ...}` (`version`, `update`, `updating`, `start_at_sign_in`, `skill`), or `null` if not launched by the Windows app.
- `change_windows_app(start_at_sign_in=None)`, `check_for_update()`: Apply settings or check GitHub for a newer release and return the updated state.
- `install_update()`, `install_agent_provider(agent_provider)`: Trigger an update or provider installation, ending the server once answered and restarting it on the same port when complete.
- `list_skill_agents()`: Lists agents the skills CLI supports and which ones have the skill installed. The first call may download Node.js.
- `install_skill(agents, mode)`, `remove_skill()`: Install the Agent Skill as `symlink` or `copy`, or remove it.

## Resources

The view reads images and references as base64 `BlobResourceContents`. Reads are refused unless the file appears in the workspace listing, the version or frame exists, the preview is named by an activity event, or the reference is authorized by the app (workspace image, pinned file, inside a `shows="files"` pinned folder, used before, chosen in a dialog, or stored as a version or run input).

- `ui://image-design/app`: Compiled single-file HTML view (`app_view()`).
- `image-design://images/{+name}`: Current workspace image file.
- `image-design://versions/{version}/{+name}`: A saved version of an image (such as `v2`).
- `image-design://thumbnails/{version}/{+name}`: WebP thumbnail fitting 256 x 256 pixels. Use `file` as `version` for the current file.
- `image-design://frames/{version}/{index}/{+name}`: One frame of an image or version as PNG, indexed from 0 (`file` for the current file).
- `image-design://frame-thumbnails/{version}/{index}/{+name}`: WebP thumbnail fitting 256 x 256 pixels for one frame.
- `image-design://previews/{run}/{index}/{+name}`: In-progress image from a run's `preview` event.
- `image-design://references/{+path}`: WebP thumbnail fitting 512 x 512 pixels of an authorized reference image.
- `image-design://reference-files/{+path}`: Full-size authorized reference image as a request sends it (PNG, JPEG, or WebP as-is; other formats rendered as PNG).
