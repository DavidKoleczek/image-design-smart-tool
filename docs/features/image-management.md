# Image management

Image management covers listing workspace images, inspecting versions and animation frames, restoring or adding versions, importing external files, organizing files and folders, relinking files moved outside the tool, reading run activity, cancelling runs, and listing generation methods. Every capability on this page is deterministic and calls no AI model.

## Listing and viewing

- `list_images` returns every image in `.image-design/` (including files placed there manually), its saved versions, the status of its last non-draft run, its last `design-image` run status, any active `drafting` run IDs, and every folder including empty ones. Once ElevenLabs has been used in the workspace, the listing also includes the active `flow` and last-read `credits`.
- `view_image` returns one image's summary along with frame-by-frame metadata (`width`, `height`, per-frame `index` and `duration_ms`) for the current file or a chosen `version`. A still image has one frame with `duration_ms=0`. Passing `frames_output` writes each frame there as `frame-<index>.png`.

## Versions

- Every generation, SVG draw, import, or version addition saves a numbered version (`v1`, `v2`, and so on) under `.agents/images/<id>/versions/` and publishes it to the image's file.
- `restore_image_version` puts an earlier version back into the image's file. If the current file was modified by hand outside the tool, those hand changes are saved as their own version first so nothing is lost. For a drawn SVG, the version's `image.py` and `image.py.lock` are restored as well.
- `add_image_version` keeps an external file (such as a crop or composite made by a script) or a completed draft as the next version of an existing image and publishes it to the image's file. For `.png` targets, any still image is converted to PNG; other formats must match the image's extension. Passing `drafts` records the draft run IDs the version was derived from; omitting `path` promotes the single named draft directly.

## Importing

- `import_image` copies one image file from anywhere on the machine into `.image-design/` as a new image with the file as `v1`, leaving the original untouched. PNG, JPEG, WebP, GIF, and SVG files are kept as-is; other still image formats (such as BMP or TIFF) are stored as PNG. Omitting `name` uses the file's name at the root; a `name` ending in `/` places it in that folder. If the file is already in `.image-design/` at `name`, it stays in place and becomes tracked from then on.
- `import_images` imports multiple files and whole folders at once into `folder` (or the top of `.image-design/`). Folders keep their nested structure, bring in only image files, and skip hidden files and folders. Collisions are automatically numbered so nothing is overwritten, and unreadable or unsupported files are reported in `refused` while valid files still import.

## Moving, copying, deleting, and folders

Use these operations rather than raw shell moves so versions, runs, and scripts stay attached to each image:

- `move_image`: Renames an image or moves it into another folder while keeping all versions and history. The extension must stay the same.
- `copy_image`: Duplicates an image along with its versions, runs, and (for drawn SVGs) script and sessions into an independent image. Refused while a run is working on the image.
- `delete_image`: Permanently deletes an image's file and all tool data kept for it, stopping any active run or draft in another process first. Refuses with `already-running` if a run is active in the calling process (cancel its handle first).
- `create_folder`: Creates a folder (and missing parent folders). Folders persist even when empty until deleted.
- `move_folder`: Renames or moves a folder and everything inside it while preserving image metadata. Refused while a run is active on any image in the folder.
- `delete_folder`: Permanently deletes every image in the folder and removes the folder (including OS metadata files such as `.DS_Store`, `Thumbs.db`, and `desktop.ini`), never deleting other non-image files. Any non-image file paths are returned and the folder stays to hold them.
- `numbered=True` (`--numbered`): On `move_image`, `copy_image`, `import_image`, `create_folder`, and `move_folder`, resolves name collisions to the first free `name (2)`, `name (3)`, and so on (for example `cactus (2).png`) instead of raising `name-in-use`.

## Relinking moved files

If image files are moved or renamed outside the tool (for example in a file manager), `relink_images` repairs the tool's records:

- `relinked`: Tracked images whose missing file matches an untracked file with identical SHA-256 content to the image's current version; automatically updated to the new path.
- `likely`: Missing images matched only by file name (for example edited and moved); left alone unless you pass those image names in `likely` to confirm.
- `gone`: Missing images with no matching file.

The app runs `relink_images` automatically when listing a workspace with missing images and untracked files.

## Activity, cancellation, and methods

- `read_image_activity` returns the ordered event history of an image across direct runs, SVG draws, `design-image` runs, and linked calls made by the image's agent on other images. Pass the returned `cursor` as `after` to fetch only new events.
- `cancel_image` stops any active generation run, draft, or agent working on an image, from any process.
- `list_image_methods` describes every creation method (`openai`, `chatgpt`, `elevenlabs`, `svg`, and `design`): whether each is ready on this machine, what to configure if not, supported formats, models, options, and the effective `design` image model order.

## Python API

In `image_design.lib` (see [Library overview](../03-library.md) for `workspace` and `ImageDesignError`):

```python
def list_images(workspace: Path | None = None) -> ImageListing: ...
def view_image(
    name: str,
    version: str | None = None,
    frames_output: Path | None = None,
    workspace: Path | None = None,
) -> ImageView: ...
def restore_image_version(name: str, version: str, workspace: Path | None = None) -> ImageSummary: ...
def add_image_version(
    name: str,
    path: Path | None = None,
    workspace: Path | None = None,
    parent: str | None = None,
    drafts: list[str] | None = None,
) -> ImageSummary: ...
def move_image(name: str, new_name: str, workspace: Path | None = None, numbered: bool = False) -> ImageSummary: ...
def copy_image(name: str, new_name: str, workspace: Path | None = None, numbered: bool = False) -> ImageSummary: ...
def import_image(
    path: Path, name: str | None = None, workspace: Path | None = None, numbered: bool = False
) -> ImageSummary: ...
def import_images(paths: list[Path], folder: str | None = None, workspace: Path | None = None) -> ImageImports: ...
def delete_image(name: str, workspace: Path | None = None) -> None: ...
def create_folder(name: str, workspace: Path | None = None, numbered: bool = False) -> str: ...
def move_folder(name: str, new_name: str, workspace: Path | None = None, numbered: bool = False) -> str: ...
def delete_folder(name: str, workspace: Path | None = None) -> list[str]: ...
def relink_images(likely: list[str] | None = None, workspace: Path | None = None) -> ImageRelinking: ...
def cancel_image(name: str, workspace: Path | None = None) -> None: ...
def read_image_activity(name: str, workspace: Path | None = None, after: str | None = None) -> ImageActivity: ...
def list_image_methods() -> ImageMethods: ...
```

Key return models:

- `ImageListing`: `workspace`, `directory`, `data_directory`, `images` (`list[ImageSummary]`), `folders`, `unreadable`, `flow`, `credits`.
- `ImageView(ImageSummary)`: adds `viewed: ImageFrames | None` (`version`, `path`, `width`, `height`, `frames` of `ImageFrame(index, duration_ms, path)`).
- `ImageImports`: `images`, `folders`, `refused` (`ImageRefusal(name, reason, message)`).
- `ImageRelinking`: `relinked`, `likely` (`ImageMove(name, new_name)`), `gone` (`list[str]`).
- `ImageActivity`: `name`, `status`, `events`, `cursor`.
- `ImageMethods`: `openai`, `chatgpt`, `elevenlabs`, `svg`, `design` (with `describe()`).

## CLI

See [CLI overview](../04-cli.md) for `--workspace`, `--json`, and exit codes.

### `list-images`

Lists every image (dimensions, versions, status), empty folders, and ElevenLabs credits if recorded.

```bash
image-design list-images [--workspace <dir>] [--json]
```

### `view-image`

Shows one image, its versions, and frame metadata, optionally writing frames as PNGs.

```bash
image-design view-image --name <name> [--version <id>] [--frames-output <dir>] [--workspace <dir>] [--json]
```

### `restore-image-version`

Restores an earlier version into the image's file (and its `image.py` for SVGs).

```bash
image-design restore-image-version --name <name> --version <id> [--workspace <dir>] [--json]
```

### `add-image-version`

Saves an external file or a draft as the next version of an image.

```bash
image-design add-image-version --name <name> [--path <file>] [--draft <run-id>]... [--workspace <dir>] [--json]
```

### `move-image` and `copy-image`

Renames, moves, or copies an image with its versions and history.

```bash
image-design move-image --name <name> --new-name <name> [--numbered] [--workspace <dir>] [--json]
image-design copy-image --name <name> --new-name <name> [--numbered] [--workspace <dir>] [--json]
```

### `import-image` and `import-images`

Imports a single image file, or multiple files and folders. `import-images` prints imported paths to stdout, refusals to stderr, and exits `1` when nothing was imported.

```bash
image-design import-image --path <file> [--name <name>] [--numbered] [--workspace <dir>] [--json]
image-design import-images <path>... [--folder <folder>] [--workspace <dir>] [--json]
```

### `delete-image`

Deletes an image and all tool data kept for it. Prints nothing.

```bash
image-design delete-image --name <name> [--workspace <dir>]
```

### `create-folder`, `move-folder`, and `delete-folder`

Manages folders in `.image-design/`. `create-folder` and `move-folder` print the resulting folder name. `delete-folder` prints only non-image files left behind.

```bash
image-design create-folder --name <folder> [--numbered] [--workspace <dir>]
image-design move-folder --name <folder> --new-name <folder> [--numbered] [--workspace <dir>]
image-design delete-folder --name <folder> [--workspace <dir>]
```

### `relink-images`

Finds images moved outside the tool and optionally confirms `likely` matches.

```bash
image-design relink-images [--likely <name>]... [--workspace <dir>] [--json]
```

### `cancel-image`

Stops any active run, draft, or agent working on an image. Prints nothing.

```bash
image-design cancel-image --name <name> [--workspace <dir>]
```

### `read-image-activity`

Prints timestamped events, current status, and the next `--after` cursor (or `ImageActivity` JSON with `--json`).

```bash
image-design read-image-activity --name <name> [--after <cursor>] [--workspace <dir>] [--json]
```

### `list-image-methods`

Lists every image creation method, readiness, supported formats, models, and options.

```bash
image-design list-image-methods [--json]
```
