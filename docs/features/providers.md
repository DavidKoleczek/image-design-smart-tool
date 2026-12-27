# Providers

Agentic capabilities (`design-image`, `draw-svg-image`, and `generate-chatgpt-image`) run through an agent provider (`codex` or `claude`). Image generation connects to an image provider (`openai`, `chatgpt`, or `elevenlabs`).

## Agent providers

Install one or both agent providers through optional package extras (`codex`, `claude`, or `all`). When no agent provider is specified, Image Design picks the first installed provider in order: `codex`, then `claude`.

- `codex`: Built on the [OpenAI Codex SDK](https://github.com/openai/codex/tree/main/sdk/python). Uses Codex sign-in (ChatGPT or API key) and `~/.codex/config.toml`. Default model: `gpt-6.3-astra`. Supports `low`, `medium`, `high`, `xhigh`, `max`, `ultra`, and (for `gpt-6.3-astra`) `persistent` reasoning effort.
- `claude`: Built on the [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python). Uses Claude Code settings and credentials (`ANTHROPIC_API_KEY` or a cloud provider). Default model: `claude-opus-5-6`. Supports `low`, `medium`, `high`, `xhigh`, and `max` reasoning effort. On Windows, uses Git Bash when installed where Claude Code expects it, and falls back to Claude Code's PowerShell tool otherwise.

`design-image` and `draw-svg-image` default to `high` reasoning effort; `generate-chatgpt-image` defaults to `medium`. A resumed session must use the same agent provider that started it.

Both agent providers implement the `Intelligence` protocol in `image_design.intelligence.interface`, and custom implementations can be passed via `intelligence` in Python.

- `capabilities/design_image/agent_setup/agent_request.py`: Prompt, craft skills, tool skill, and `image-design` launcher for `design-image`.
- `capabilities/svg_image/agent_setup/agent_request.py`: Prompt, work folder, and build-check follow-up for `draw-svg-image`.
- `capabilities/chatgpt_image/agent_setup/agent_request.py`: Prompt template and generated-image folder for `generate-chatgpt-image`.
- `intelligence/codex/setup.py` and `intelligence/claude/setup.py`: SDK configuration built from `AgentRequest` (with provider telemetry disabled).

## Intelligence models

`list-intelligence-models` returns the curated vision-capable models for installed agent providers, their accepted reasoning efforts, and the default choice. Capabilities also accept any other model ID supported by the selected agent provider.

## Image providers

An image provider serves image models: `openai`, `chatgpt`, or `elevenlabs`. Models share the same ID across providers that offer them (for example, `gpt-image-2.6-sunburst` on both `openai` and `elevenlabs`).

- `openai`: Calls the OpenAI Images API directly. Requires the `openai` extra and an API key.
- `chatgpt`: Uses Codex's built-in image generation tool on a ChatGPT subscription. Requires the `codex` extra signed in with ChatGPT.
- `elevenlabs`: Calls ElevenLabs's hosted [MCP server](https://elevenlabs.io/docs/eleven-api/resources/mcp-server) using the OAuth sign-in of any installed agent provider (`codex` or `claude`). Sign in once with `sign-in-image-provider`, which opens a browser and applies to every workspace.

`list-image-providers` checks whether each image provider can make images from this machine by querying installed agent runtimes (taking a few seconds). Each provider reports `ready`, any setup `problem`, and per-agent `sign_ins`.

## OpenAI API key

`generate-openai-image` uses `OPENAI_API_KEY` from the environment when set, and otherwise falls back to a key saved in the operating system's credential store (Windows Credential Manager, macOS Keychain, or Linux Secret Service).

- The key is never written to any file of the tool and is never returned by any API or MCP tool.
- `openai_api_key_status` reports only `source` (`"environment"`, `"saved"`, or `None`) and `saved` (`bool`).
- On systems without a credential store, `save_openai_api_key` raises `ImageDesignError` and `OPENAI_API_KEY` should be used instead.

## Tool config

Global tool defaults live in `config.json` inside the user config directory (see [Storage](../06-storage.md#user-config-directory)) and apply to every workspace.

- `design_image_models`: Ordered list of `ImageModelChoice` values (`provider/model` or `chatgpt`) that `design-image` picks from when no provider or model is specified. The first choice whose provider is ready and supports the target image format wins; unlisted models follow in the tool's default provider order (`openai`, `chatgpt`, `elevenlabs`). An empty list uses the tool's default order.
- Models no longer offered by the tool are skipped safely on read; `update_config` rejects unrecognized models. A bare model ID without a provider prefix resolves to `openai` for compatibility with older configs. If `config.json` exists but is invalid, `read_config` raises `ImageDesignError` rather than silently ignoring user settings.

## Python API

In `image_design.lib`:

```python
def list_agent_providers() -> AgentProviders: ...
def list_intelligence_models(structured: bool = False) -> str | IntelligenceModels: ...
def list_image_providers() -> ImageProviders: ...
def sign_in_image_provider(
    image_provider: ImageProvider = "elevenlabs",
    agent_provider: AgentProvider | None = None,
) -> AgentProvider: ...
def openai_api_key_status() -> OpenAIKeyStatus: ...
def save_openai_api_key(key: str) -> None: ...
def clear_openai_api_key() -> None: ...
def read_config() -> ImageDesignConfig: ...
def update_config(
    design_image_models: list[ImageModelChoice | str] | None = None,
) -> ImageDesignConfig: ...
def config_path() -> Path: ...
```

- `list_agent_providers` starts each installed runtime and returns `AgentProviders` (`agent_providers` with `agent_provider`, `installed`, `signed_in`, `signed_in_with`, and `problem`, never exposing account emails). Has `describe()`.
- `list_intelligence_models` returns text by default, or `IntelligenceModels` when `structured=True`.
- `list_image_providers` returns `ImageProviders` (with `describe()`).
- `sign_in_image_provider` signs an agent provider in to ElevenLabs in the terminal and browser and returns which agent provider was signed in. Raises `ImageDesignError` with reason `mcp-not-signed-in` if sign-in did not complete.
- `ImageModelChoice(provider=..., model=...)` formats via `str()` as `provider/model` (such as `elevenlabs/muse-image-2`) or `chatgpt`, and accepts that string form in `update_config`.

## CLI

See [CLI overview](../04-cli.md) for `--json` and exit codes.

### `list-agent-providers`

Reports installation and sign-in status for `codex` and `claude`.

```bash
image-design list-agent-providers [--json]
```

### `list-intelligence-models`

Lists the default agent choice and curated models and reasoning efforts for installed agent providers.

```bash
image-design list-intelligence-models [--json]
```

### `list-image-providers`

Reports readiness and setup guidance for `openai`, `chatgpt`, and `elevenlabs`.

```bash
image-design list-image-providers [--json]
```

### `sign-in-image-provider`

Signs an agent provider in to ElevenLabs in a browser. Prints which agent provider was signed in, or exits `1` when sign-in fails.

```bash
image-design sign-in-image-provider [--image-provider elevenlabs] [--agent-provider codex|claude]
```

### `config`

Shows global defaults (and `config.json` path), or updates `design_image_models`. Pass `--design-image-models ""` to restore the tool's default order.

```bash
image-design config [--design-image-models <p/m,p/m>] [--json]
```
