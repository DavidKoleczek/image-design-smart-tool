# Designing images

Use `design-image` when you want an agent to plan prompts, inspect references and history, run image generation calls, and iterate on an image. For a direct call with your own finished prompt, use one of the commands in [Generating images](generating-images.md). For vector graphics drawn with code, see [SVG images](svg-images.md).

## Agent-driven design

`design-image` starts an agent in the workspace to create or edit an image by directing an image model.

- The agent runs in the workspace with this installation's `image-design` on its `PATH`, the tool's own skill, and craft skills for prompting and editing (`editing-images`, `prompting-openai-images`, `prompting-chatgpt-images`, `prompting-nano-banana-images`, and `prompting-muse-images`).
- It inspects the image, its version history, attached references, marks, masks, and project files, then invokes the chosen image provider's command (`generate-openai-image`, `generate-chatgpt-image`, or `generate-elevenlabs-image`).
- It may make several calls, generate drafts, or run scripts for exact edits such as crops or composites before recording the next version with `add-image-version`.
- Any generation settings passed on the `design-image` request (`size`, `quality`, `complexity`, `background`, `aspect_ratio`, `resolution`, `thinking_level`) are forwarded to the agent with the exact flags to pass. Settings left unset are chosen by the agent. Passing a setting that the selected image model does not support is refused before the agent starts.
- `name` cannot end in `.svg` (use `draw-svg-image` for SVGs).

## Image model selection

`design-image` binds the agent to one image provider and model for the run:

- Specify `--image-provider` (`openai`, `chatgpt`, or `elevenlabs`), `--image-model`, or both. ChatGPT chooses its own image model, so passing `--image-model` with `chatgpt` is refused.
- When either is omitted, Image Design picks the first matching model from `design_image_models` in [tool config](providers.md#tool-config) (followed by remaining models in the tool's default order) whose provider is set up and supports the target image's extension. For example, a `.gif` skips `chatgpt` and non-animated models.
- Calls the agent tries to make to a different provider or model are refused before anything is sent, and calls that omit a model default to the selected one.

## Sessions, history, and linked runs

- Each image keeps its own agent history in `.agents/images/<id>/designs.json`, beside `runs.json`. Only one agent can work on a given image at a time.
- A new session receives the image's history: each earlier call written as the command that reproduces it, along with what it produced.
- Passing `resume_session=True` continues the image's last agent session, or a session ID continues that specific session. A resumed session is told only what changed since its last turn, such as a manual call made in between. Resuming requires the same agent provider that started the session.
- Every generation call made by the agent runs as its own run naming the agent's run as `parent` (propagated automatically through `IMAGE_DESIGN_PARENT`). Calls the agent makes on other images are linked in `links.jsonl`, so `read_image_activity` on the agent's image includes them.
- The agent run's own result has no `versions` list because the child calls create the versions.

## References, marks, masks, versions, and frames

- `references`: Attached images the agent inspects and may pass on to image calls.
- `marks`: Shapes drawn over the image with optional notes (see [Marks](generating-images.md#marks)). The agent is shown the marked image, told each mark's note, and given the mark files (without notes) to pass to image calls.
- `mask`: A PNG matching the image's dimensions, transparent where changes are allowed, passed to the agent for calls that support masks.
- `version` and `frame`: Target a specific saved version (and frame index for animations) instead of the current file.

## Steering and cancelling

While an agent is working on an image, any process can send follow-up instructions with `steer-image` (optionally attaching new references or marks drawn on the current file) or stop the agent and its active calls with `cancel-image`.

- Steering messages are delivered within about a second through files in the run directory.
- Runs can execute in the foreground or detached (`detach=True` / `--detach`) so the agent continues after the caller exits.

## Python API

In `image_design.lib` (see [Library overview](../03-library.md) for `workspace` and `ImageDesignError`):

```python
async def design_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    mask: Path | None = None,
    version: str | None = None,
    frame: int | None = None,
    resume_session: bool | str = False,
    image_provider: ImageProvider | None = None,
    image_model: str | None = None,
    size: tuple[int, int] | None = None,
    quality: OpenAIImageQuality | None = None,
    complexity: OpenAIImageComplexity | None = None,
    background: OpenAIImageBackground | None = None,
    aspect_ratio: str | None = None,
    resolution: str | None = None,
    thinking_level: str | None = None,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    reasoning_effort: ReasoningEffort = DEFAULT_REASONING_EFFORT,
    timeout_seconds: int | None = None,
    origin: str | None = None,
    detach: bool = False,
    intelligence: Intelligence | None = None,
) -> DesignRun: ...


def steer_image(
    name: str,
    message: str,
    workspace: Path | None = None,
    origin: str | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
) -> None: ...
```

Example:

```python
run = await design_image(
    prompt="Less detail: no flower buds or spines. Keep the shading.",
    name="concepts/cactus.png",
    resume_session=True,
)
result = await run.result()
```

- `design_image` returns a `DesignRun` (an [`ImageRun`](generating-images.md#runs-and-signals) with `session_id` and `steer(message, origin, references, marks)`).
- `events()` yields `started` (with `data["method"] == "design"`), `agent` events for each agent action, `steered` events for steering messages, and the terminal event.
- `timeout_seconds` defaults to `None` (no limit). `reasoning_effort` defaults to `high`.
- `intelligence` substitutes a custom `Intelligence` implementation (for testing; incompatible with `detach=True`).
- `steer_image` sends a steering message from any process; raises `ImageDesignError` when no agent is running on `name`.

## CLI

See [CLI overview](../04-cli.md) for `--workspace`, `--json`, argument syntax, and exit codes.

### `design-image`

Streams agent messages and tool calls to stderr, then prints the agent's final message and the image path to stdout. With `--json`, prints one JSON event per line to stdout. Exits `0` when done and `1` on failure, timeout, or cancellation; `Ctrl+C` cancels the run.

```bash
image-design design-image <prompt> --name <name> [options]
```

- `<prompt>`: Plain-language request for the agent.
- `--name`: Image path in `.image-design/` (cannot end in `.svg`). A new name creates the image; an existing name edits it.
- `--reference <path>`: Repeatable reference image path.
- `--marks <path>`: JSON file containing a list of marks.
- `--mask <path>`: Mask PNG matching the image's size.
- `--version <id>`: Version the request refers to (defaults to the current file).
- `--frame <n>`: Frame index (from `0`) for an animation.
- `--resume-session true|false|<id>`: Continue the image's last session or a specific session ID (default `false`).
- `--image-provider openai|chatgpt|elevenlabs`: Image provider the agent uses.
- `--image-model <id>`: Image model the agent uses (see `list-image-methods`).
- `--size <W>x<H>`, `--quality <v>`, `--complexity <v>`, `--background <v>`, `--aspect-ratio <W:H>`, `--resolution <v>`, `--thinking-level <v>`: Settings forwarded to the agent's image calls.
- `--agent-provider codex|claude`: Agent provider (see [Providers](providers.md)).
- `--model <id>`: Agent model ID (see `list-intelligence-models`).
- `--reasoning-effort <level>`: Agent reasoning effort (default `high`).
- `--timeout-seconds <n>|none`: Time limit in seconds, or `none` (default `none`).
- `--origin <name>`: Caller label recorded on the run.
- `--detach`: Start the agent in a background process and return immediately.

### `steer-image`

Sends a message to the agent currently working on an image. Prints nothing.

```bash
image-design steer-image --name <name> --message <text> [--reference <path>]... [--marks <path>] [--origin <name>] [--workspace <dir>]
```
