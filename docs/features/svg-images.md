# SVG images

`draw-svg-image` creates or edits an `.svg` image by running an agent that builds it with code, renders it, inspects the render, and refines it until it matches the request. Deterministic helpers let you steer a running drawing, measure an SVG against its budgets, and export it to raster formats.

## How drawing works

- The agent works in `.agents/images/<id>/work/`, writing a Python script (`image.py`) with inline dependencies and running it via `uv run --script` to generate the SVG.
- It renders the SVG with [resvg](https://github.com/linebender/resvg), visually inspects the render, and iterates on what does not match the prompt.
- Each logical part of the drawing is placed in a named SVG group so later edits can modify individual parts without redrawing everything.
- When the agent finishes, Image Design verifies that `image.py` was built after its last edit; if not, it builds once and feeds the result back to the agent before keeping the final build. The saved `.svg` is always reproducible from `image.py`.
- `image.py` and `image.py.lock` are kept in `.agents/images/<id>/` and tracked by git (not gitignored), so anyone who clones the project can continue editing the drawing. Each saved version also keeps its own copy of `image.py` and `image.py.lock`, and `restore-image-version` restores both the `.svg` and its script.
- To convert a raster image into a vector drawing, pass the raster image in `references` with a new `.svg` name.

## Budgets, references, marks, and sessions

- `canvas`: Drawing width and height in pixels. Defaults to `512 x 512` for a new drawing; omitted on an edit keeps the existing canvas.
- `max_bytes`: Optional upper bound on the SVG file size in bytes. Omitted on an edit keeps the previous value; `None` (`none` in CLI) removes the limit.
- `references`: Any images shown to the agent alongside the prompt.
- `marks`: Drawn on the rendered preview shown to the agent. The tool also identifies which named SVG groups fall under each mark.
- `resume_session`: Pass `True` to continue the drawing's last agent session, or a session ID to continue that session. If a run stops early, its work folder is kept and `resume_session=True` continues from there. Resuming requires the same agent provider that started the session.

## Steering, checking, and exporting

None of these three operations calls an AI model:

- `steer-svg-image`: Sends a message (with optional references and marks drawn on the latest render) to an agent currently drawing an SVG, from any process.
- `check-svg-image`: Measures an SVG against its budgets (dimensions, shapes, colors, byte size, named parts, text element count, and features resvg skips). Reports facts only; nothing passes or fails. An SVG not drawn by the tool is measured against its own dimensions.
- `export-svg-image`: Renders an SVG (or a specific saved `version`) to `.png`, `.jpg`, or `.webp` at `scale` times its canvas size. Because `.jpg` has no transparency, transparent regions render white.

resvg renders static SVG only and silently skips unsupported features such as scripts, animation, and `foreignObject`; `check-svg-image` detects and reports those directly from the SVG markup, and counts text elements since font rendering depends on installed system fonts.

## Python API

In `image_design.lib` (see [Library overview](../03-library.md) for `workspace`, `NotGiven`, and `ImageDesignError`):

```python
async def draw_svg_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    canvas: tuple[int, int] | NotGiven = NOT_GIVEN,
    max_bytes: int | NotGiven | None = NOT_GIVEN,
    resume_session: bool | str = False,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    reasoning_effort: ReasoningEffort = DEFAULT_REASONING_EFFORT,
    timeout_seconds: int | None = 600,
    origin: str | None = None,
    detach: bool = False,
    intelligence: Intelligence | None = None,
) -> SvgRun: ...


def steer_svg_image(
    name: str,
    message: str,
    workspace: Path | None = None,
    origin: str | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
) -> None: ...


def check_svg_image(name: str, workspace: Path | None = None) -> SvgCheck: ...


def export_svg_image(
    name: str,
    output: Path,
    scale: float = 1,
    version: str | None = None,
    workspace: Path | None = None,
) -> Path: ...
```

Example:

```python
run = await draw_svg_image(
    prompt="A flat vector sailboat on calm water at sunset. No text.",
    name="sailboat.svg",
)
result = await run.result()
```

- `draw_svg_image` returns an `SvgRun` (an [`ImageRun`](generating-images.md#runs-and-signals) with `session_id` and `steer(message, origin, references, marks)`). Its `events()` include `agent` actions, `preview` events with each rendered PNG path, and `steered` events. `timeout_seconds` defaults to `600` (`None` for no limit). `intelligence` overrides the agent runtime for tests (incompatible with `detach=True`).
- `check_svg_image` returns `SvgCheck` (with `describe()`).
- `export_svg_image` returns the path of the rendered file written.

## CLI

See [CLI overview](../04-cli.md) for `--workspace`, `--json`, argument syntax, and exit codes.

### `draw-svg-image`

Streams agent progress to stderr and prints the `.svg` path to stdout (or one JSON event per line with `--json`). Exits `0` on completion and `1` on failure, timeout, or cancellation; `Ctrl+C` cancels the run.

```bash
image-design draw-svg-image <prompt> --name <name>.svg [options]
```

- `<prompt>`: What to draw or change.
- `--name`: Path in `.image-design/` ending in `.svg`.
- `--reference <path>`: Repeatable reference image path.
- `--marks <path>`: JSON file containing a list of marks.
- `--canvas <W>x<H>`: Canvas size (default `512x512` for new drawings; kept on edits).
- `--max-bytes <n>|none`: Maximum SVG size in bytes, or `none`.
- `--resume-session true|false|<id>`: Continue the drawing's last session or a specific session ID (default `false`).
- `--agent-provider codex|claude`, `--model <id>`, `--reasoning-effort <level>`: Agent configuration (see [Providers](providers.md)).
- `--timeout-seconds <n>|none`: Time limit in seconds, or `none` (default `600`).
- `--origin <name>`: Caller label recorded on the run.
- `--detach`: Run in a background process and return immediately.

### `steer-svg-image`

Sends a message to the agent drawing an SVG. Prints nothing.

```bash
image-design steer-svg-image --name <name>.svg --message <text> [--reference <path>]... [--marks <path>] [--origin <name>] [--workspace <dir>]
```

### `check-svg-image`

Measures an SVG against its budgets and prints a summary (or `SvgCheck` JSON with `--json`).

```bash
image-design check-svg-image --name <name>.svg [--workspace <dir>] [--json]
```

### `export-svg-image`

Renders an SVG (or one of its versions) to `.png`, `.jpg`, or `.webp` and prints the written path.

```bash
image-design export-svg-image --name <name>.svg --output <path> [--scale <n>] [--version <id>] [--workspace <dir>]
```
