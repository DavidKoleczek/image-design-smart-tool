# Generating images

Direct image generation calls an image provider with the prompt you write: OpenAI Images API (`generate-openai-image`), ChatGPT through Codex (`generate-chatgpt-image`), or ElevenLabs (`generate-elevenlabs-image`). Each function creates a new image when `name` is new, or edits and versions an existing image when `name` already exists. See [Providers](providers.md) for setup and credentials.

## OpenAI Images API

`generate-openai-image` calls an OpenAI image model directly through the Images API. It requires the `openai` extra and an OpenAI API key (from `OPENAI_API_KEY` or [saved in the credential store](providers.md#openai-api-key)).

- Formats: `.png`, `.jpg`, `.webp`, and `.gif` (animations).
- Models: `gpt-image-2.6-sunburst` (default) or the faster `gpt-image-2.6-flare`.
- References: PNG, JPEG, and WebP files are sent as-is; any other image format (such as SVG, GIF, or TIFF) is converted to PNG at its own size.
- Marks and masks: Marks are rendered on a separate transparent layer so the source image is sent unmarked. Masks are PNGs matching the edited image's dimensions, transparent where changes are allowed, for still-image edits only, and cannot be combined with marks.
- Size and output options: Omitted options use the API default, except `size` on an edit, which defaults to the edited image's dimensions rounded to the nearest accepted size. `list-image-methods` reports exact dimension limits, qualities, complexities, backgrounds, and frame bounds.
- Animations (`.gif`): Set `frames` (2 to 16) and `frame_ms` (20 to 2000). Editing a `.gif` keeps its frame count and duration when omitted. Use `frame` (from 0) to pick which frame to send for an edit.
- Previews: Request 0 to 3 in-progress preview images (`previews`). Each preview adds 100 output tokens to cost and is emitted as a `preview` event without becoming a version. Animations have no previews.
- Billing and retries: Failed or timed-out requests are never retried because the API may still bill them. `result().usage` reports API token counts and USD cost at published model prices.

## ChatGPT (through Codex)

`generate-chatgpt-image` creates or edits a `.png` image using the image generation tool built into Codex. A Codex agent forwards your prompt as written and stops as soon as the image arrives.

- Billing: Uses Codex's ChatGPT sign-in and counts against that ChatGPT plan, needing no API key. If Codex is signed in with an API key instead, the call fails before sending anything. Requires the `codex` extra. `result().usage` is `None`.
- Formats and options: Always outputs `.png`. Masks and animations are not supported. ChatGPT chooses the image model, size, and quality, so an edit can return a different size than its source. Pass `transparent=True` to request a transparent background.
- Images and marks: Up to 5 images per request, counting the edited image and its marked copy. Marks are drawn onto a copy of the edited image sent second, so references begin at image 3.
- Carrier agent: `model` (default `gpt-6.3-astra`) and `reasoning_effort` (default `medium`) configure the Codex agent that invokes the image tool, not the image model itself.

## ElevenLabs

`generate-elevenlabs-image` creates or edits images using models hosted on ElevenLabs's [MCP server](https://elevenlabs.io/docs/eleven-api/resources/mcp-server). Code calls the server using an installed agent provider's stored OAuth sign-in (`sign-in-image-provider`); no AI agent runs.

- Models: `gpt-image-2.6-sunburst` (default), `gpt-image-2.6-flare`, `gemini-nano-banana-3`, and `muse-image-2`. Each model entry in `ELEVENLABS_IMAGE_MODELS` defines its supported settings, whether it accepts an exact `size`, its formats (`.png`, plus `.gif` for GPT Image models), supported `.gif` frame counts, and maximum image count. Run `list-image-methods` to inspect every model's options.
- Marks and masks: Marks are drawn on a copy of the image sent second (same as ChatGPT). Masks are not supported.
- Aspect ratio, resolution, and size: On edits, omitted `aspect_ratio` and `resolution` preserve the image's shape and nearest resolution; for models supporting `size`, an omitted `size` preserves the rounded image size.
- Flows and nodes: All ElevenLabs images in a workspace share one ElevenLabs flow named `<workspace-folder> (Image Design)` (tracked in `.agents/elevenlabs/flows.json`). Each image has one node on that flow that keeps every image made for it; deleted flows or nodes are recreated automatically. Pass `new_flow=True` to start a new flow for subsequent images.
- Credits and cancellation: Account credits are read before each image and returned in `list_images` (ElevenLabs updates the counter a few minutes behind). The `sent` event includes `node_url`, and `result().usage` reports `credits` and pre-discount USD `cost`. Stopping or timing out a run does not stop ElevenLabs from finishing and billing an image it already started.

## Marks

A `Mark` describes a visual annotation drawn over the image being edited:

```python
class Mark(BaseModel):
    shape: Literal["circle", "box", "arrow", "sketch"]
    points: list[tuple[float, float]]
    strokes: list[list[tuple[float, float]]] = []
    color: str = "red"
    note: str = ""
    numbered: bool = False
```

- `points` (at least 2 `(x, y)` fractions of image width and height from the top left): two opposite corners for a circle or box, tail then head for an arrow, or points along a sketch. Extra strokes of a multi-stroke sketch go in `strokes`.
- Setting `numbered=True` draws a colored badge with the mark's 1-based index so the prompt can refer to marks by number (such as "make 2 blue").

## Drafts

Passing `draft=True` (`--draft`) tries an edit on an existing versioned image without changing the image file or adding a version:

- The result is saved inside the run folder (`runs/<run_id>/draft.<ext>`) and returned on `result().draft` (with a `draft` event).
- Drafts do not lock the image, so multiple drafts can run concurrently with each other and with a non-draft run.
- Keep a draft (or a composite built from several drafts) as the next version with [`add_image_version`](image-management.md#versions).

## Runs and signals

Each generation function returns an `ImageRun` as soon as the request starts. Only one non-draft run can work on an image at a time; concurrent non-draft requests raise `ImageDesignError` with reason `already-running`.

```python
class ImageRun(Protocol):
    name: str
    directory: Path
    data_directory: Path
    run_id: str
    folder: Path

    def events(self) -> AsyncIterator[ImageEvent]: ...
    async def cancel(self) -> None: ...
    async def result(self) -> ImageResult: ...


def stopped_by_signals(run: ImageRun) -> AbstractContextManager[None]: ...
```

- `events()` streams each step (`started`, `sent`, `preview`, `draft`, and terminal events) as it happens.
- `result()` awaits completion and returns `ImageResult` (`status`, `versions` or `draft`, and `usage`).
- `detach=True` executes the request in a separate process that survives if the caller exits.
- `parent` links a call to a `design_image` agent run; when `None`, it reads `IMAGE_DESIGN_PARENT` if set.
- `stopped_by_signals(run)` cancels `run` on process-terminating signals (`Ctrl+C`, console close) and restores handlers on exit.

## Previewing requests

`preview_openai_image_request`, `preview_chatgpt_image_request`, and `preview_elevenlabs_image_request` validate arguments and return what a call would send without making network requests, checking API keys or sign-ins, or writing files:

```python
class ImageRequestPreview(BaseModel):
    method: ImageMethod
    name: str
    edits: bool
    prompt: str
    added: str | None
    images: list[ImageRequestImage]
    parameters: dict[str, str | int | bool]


class ImageRequestImage(BaseModel):
    role: Literal["source", "marked-copy", "reference", "marks", "mask"]
    path: Path | None
```

- `added` contains the text appended after your prompt when marks are present (or `None` otherwise).
- `images` lists every image in the exact order it would be sent (`path=None` for generated mark overlays).
- `parameters` uses the target provider's parameter names (including computed edit `size` for OpenAI, `transparent_background` and carrier Codex settings for ChatGPT, and ElevenLabs parameter names).

## Python API

In `image_design.lib` (see [Library overview](../03-library.md) for `workspace` and `ImageDesignError`):

```python
async def generate_openai_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    mask: Path | None = None,
    version: str | None = None,
    frame: int | None = None,
    model: str | None = None,
    size: tuple[int, int] | None = None,
    quality: OpenAIImageQuality | None = None,
    complexity: OpenAIImageComplexity | None = None,
    background: OpenAIImageBackground | None = None,
    compression: int | None = None,
    frames: int | None = None,
    frame_ms: int | None = None,
    previews: int = 0,
    timeout_seconds: int = 600,
    origin: str | None = None,
    detach: bool = False,
    parent: str | None = None,
    draft: bool = False,
) -> ImageRun: ...


async def generate_chatgpt_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    version: str | None = None,
    transparent: bool = False,
    model: str | None = None,
    reasoning_effort: ReasoningEffort = DEFAULT_CHATGPT_REASONING_EFFORT,
    timeout_seconds: int = 600,
    origin: str | None = None,
    detach: bool = False,
    intelligence: Intelligence | None = None,
    parent: str | None = None,
    draft: bool = False,
) -> ImageRun: ...


async def generate_elevenlabs_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    version: str | None = None,
    frame: int | None = None,
    model: str | None = None,
    aspect_ratio: str | None = None,
    resolution: str | None = None,
    size: tuple[int, int] | None = None,
    quality: str | None = None,
    background: str | None = None,
    thinking_level: str | None = None,
    frames: int | None = None,
    frame_ms: int | None = None,
    new_flow: bool = False,
    timeout_seconds: int = 600,
    origin: str | None = None,
    detach: bool = False,
    parent: str | None = None,
    draft: bool = False,
) -> ImageRun: ...


def preview_openai_image_request(prompt: str, name: str, ...) -> ImageRequestPreview: ...
def preview_chatgpt_image_request(prompt: str, name: str, ...) -> ImageRequestPreview: ...
def preview_elevenlabs_image_request(prompt: str, name: str, ...) -> ImageRequestPreview: ...
```

Example:

```python
run = await generate_openai_image(
    prompt="A paper-cut cactus in a terracotta pot on a cream background.",
    name="concepts/cactus.png",
)
result = await run.result()
```

## CLI

See [CLI overview](../04-cli.md) for `--workspace`, `--json`, argument syntax, and exit codes.

All three commands stream progress to stderr, print the path of the created image (or draft file with `--draft`) to stdout, exit `0` on completion and `1` on failure, timeout, or cancellation, and cancel on `Ctrl+C`.

Shared options across all three commands:

- `--name <name>`: Target path in `.image-design/`. Creates a new image or edits an existing one.
- `--reference <path>`: Repeatable reference image path.
- `--marks <path>`: JSON file containing a list of marks.
- `--version <id>`: Version to edit (defaults to the current file).
- `--timeout-seconds <n>`: Maximum run duration in seconds (default `600`).
- `--origin <name>`: Caller label recorded on the run (such as `app`).
- `--detach`: Run in a background process and exit as soon as the run starts.
- `--draft`: Save the edit as a draft without modifying the image file or versions.
- `--workspace <dir>`, `--json`: Standard workspace and JSON event stream options.

### `generate-openai-image`

```bash
image-design generate-openai-image <prompt> --name <name> [options]
```

Additional options:

- `--mask <path>`: PNG mask matching the edited image's size (still edits only; not with `--marks`).
- `--frame <n>`: Animation frame index to send (from `0`, default first frame).
- `--model <id>`: `gpt-image-2.6-sunburst` (default) or `gpt-image-2.6-flare`.
- `--size <W>x<H>`: Output dimensions (API default on create; rounded source dimensions on edit).
- `--quality <v>`: `low`, `medium`, `high`, `xhigh`, `max`, or `auto`.
- `--complexity <v>`: `low`, `medium`, or `high`.
- `--background <v>`: `transparent` (`.png` or `.webp`), `opaque`, or `auto`.
- `--compression <0-100>`: Compression level for `.jpg` or `.webp`.
- `--frames <2-16>`, `--frame-ms <20-2000>`: Frame count and frame duration in milliseconds for `.gif`.
- `--previews <0-3>`: In-progress preview images to receive before the final image (default `0`; none for `.gif`).

### `generate-chatgpt-image`

```bash
image-design generate-chatgpt-image <prompt> --name <name>.png [options]
```

Additional options:

- `--transparent`: Request a transparent background.
- `--model <codex-model>`: Codex model carrying the request (not the image model; default `gpt-6.3-astra`).
- `--reasoning-effort <level>`: Reasoning effort for that Codex model (default `medium`).

### `generate-elevenlabs-image`

```bash
image-design generate-elevenlabs-image <prompt> --name <name> [options]
```

Additional options:

- `--frame <n>`: Animation frame index to send (from `0`, default first frame).
- `--model <id>`: `gpt-image-2.6-sunburst` (default), `gpt-image-2.6-flare`, `gemini-nano-banana-3`, or `muse-image-2`.
- `--aspect-ratio <W:H>`, `--resolution <1K|2K|4K|8K>`: Output shape and resolution (kept from the source image on edit when omitted).
- `--size <W>x<H>`: Exact dimensions in place of aspect ratio and resolution (for models that support custom sizes).
- `--quality <v>`, `--background <v>`, `--thinking-level <v>`: Model-specific output settings (see `list-image-methods`).
- `--frames <n>`, `--frame-ms <20-2000>`: Frame count and duration for `.gif` models.
- `--new-flow`: Start a new ElevenLabs flow for the workspace from this image onward.
