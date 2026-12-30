<h1 align="center">Image Design Smart Tool</h1>

<p align="center">Create, edit, and organize your project's images with AI in one workspace.</p>

<p align="center">
  <a href="https://davidkoleczek.github.io/image-design-smart-tool/">Website</a> |
  <a href="https://davidkoleczek.github.io/image-design-smart-tool/evals/">Evaluations</a> |
  <a href="docs/01-index.md">Documentation</a> |
  <a href="https://github.com/DavidKoleczek/image-design-smart-tool/releases/latest">Releases</a>
</p>

https://github.com/user-attachments/assets/8aa0c441-6283-463e-94a5-46f8da648919

Image Design is a [Smart Tool](https://github.com/microsoft/amplifier-smart-tools) that you can drive from a coding agent, the command line, Python, or the bundled app.

## Quickstart

1. Ask your agent:

   > Go to https://github.com/DavidKoleczek/image-design-smart-tool and install it.

   On Windows, you can install the [desktop app](https://github.com/DavidKoleczek/image-design-smart-tool/releases/latest) instead.

   If your agent renders [MCP Apps](https://github.com/modelcontextprotocol/ext-apps), it also registers `image-design mcp` so the app can open inline.

1. Then ask for the images you want:

   > Design a paper-cut cactus in a terracotta pot in the style of style.png and open it in the app.

   > Draw a flat vector sailboat on calm water at sunset as sailboat.svg with no text, and export it at 2x to sailboat.png.

   > Import the concept art in ~/Pictures/references so I can mark up changes I want in the app.

## How it works

Every command works in a workspace (the top-level directory of your project) and keeps images in `.image-design/`.
Versions, run history, SVG scripts, and app state live in `.image-design/.agents/`, gitignored except for image records and SVG source scripts so drawings stay reproducible in version control.

- Agent-driven design: `design-image` runs an agent (via the [OpenAI Codex SDK](https://github.com/openai/codex/tree/main/sdk/python) or [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python)) in your workspace. Describe what you want with optional references, marks, or masks; the agent plans prompts, calls your configured image provider ([OpenAI Images API](https://platform.openai.com/api-keys), ChatGPT through Codex, or [ElevenLabs](https://elevenlabs.io)), and saves versioned images into `.image-design/`. Follow-up requests can resume the same session.
- Vector graphics: `draw-svg-image` runs an agent that builds an `.svg` with Python, renders and inspects it with [resvg](https://github.com/linebender/resvg), keeps its script versioned with the project, and exports to `.png`, `.jpg`, or `.webp`.
- App: Browse workspace images, draw markup annotations or paint masks directly on the canvas, compare versions, play GIF frames, organize pinned references, and launch requests. It runs in a browser, inline in hosts that render [MCP Apps](https://github.com/modelcontextprotocol/ext-apps), or from the Windows system tray.

## Command line

Launch the app from any directory:

```bash
# Serve the app in your browser (reopens the last workspace, or pass --workspace <dir>)
image-design app

# Serve the app over stdio for an MCP App host (see image-design mcp --help)
image-design mcp
```

Workspace commands (default to the current directory, or pass `--workspace <dir>`):

```bash
# Design an image with an agent, optionally referencing another image
image-design design-image "A paper-cut cactus in a terracotta pot, in the style of the reference." --name concepts/cactus.png --reference style.png

# Continue the same agent session to refine the image
image-design design-image "Less detail, and keep the shading." --name concepts/cactus.png --resume-session true

# Draw a vector image with code
image-design draw-svg-image "A flat vector sailboat on calm water at sunset. No text." --name sailboat.svg

# Import existing images or whole folders into the workspace
image-design import-images ~/Pictures/references logo.png --folder references
```

Run `image-design -h` for every command, or `image-design <command> --help` for full usage.
Every capability except `mcp` is also available in Python through `image_design.lib`.

## Installation

### Windows app

Download [ImageDesignSetup.exe](https://github.com/DavidKoleczek/image-design-smart-tool/releases/latest) to install the tool, the skill, and a tray app with updates and settings (see [Windows app](docs/07-windows-app.md)).

### Manual install

Prerequisites:

- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Node.js](https://nodejs.org/), for the `npx skills` commands
- For agentic capabilities (`design-image`, `draw-svg-image`, and `generate-chatgpt-image`), at least one agent provider:
  - `codex`: the [Codex CLI](https://github.com/openai/codex) signed in with ChatGPT or an API key. See [authentication](https://developers.openai.com/codex/auth). `generate-chatgpt-image` requires a ChatGPT sign-in.
  - `claude`: `ANTHROPIC_API_KEY`, or another supported [Claude Agent SDK authentication](https://code.claude.com/docs/en/agent-sdk/quickstart) method.
- At least one image provider (not needed for `draw-svg-image` or organizing images):
  - An `OPENAI_API_KEY` from the [OpenAI API](https://platform.openai.com/api-keys)
  - The [Codex CLI](https://github.com/openai/codex) signed in with ChatGPT
  - An [ElevenLabs](https://elevenlabs.io) account signed in once through ElevenLabs's [MCP server](https://elevenlabs.io/docs/eleven-api/resources/mcp-server).

Install the Agent Skill and the CLI:

```bash
# Install the Agent Skill so your coding agent knows how to use it
npx skills add DavidKoleczek/image-design-smart-tool

# Install the CLI with all extras (or choose [codex], [claude], [openai], or no extra)
uv tool install "image-design[all] @ git+https://github.com/DavidKoleczek/image-design-smart-tool"

# Check provider setup, and sign in to ElevenLabs if using it
image-design list-agent-providers
image-design list-image-providers
image-design sign-in-image-provider
```

If your agent renders [MCP Apps](https://github.com/modelcontextprotocol/ext-apps), register `image-design mcp` as an MCP server (`image-design mcp --help` has the configuration).
Optionally install the Smart Tools skill so your agent knows about Smart Tools: `npx skills add microsoft/amplifier-smart-tools`.

### Python library

```bash
uv add "image-design[all] @ git+https://github.com/DavidKoleczek/image-design-smart-tool"
```

### Update and uninstall

The Windows app updates from its tray icon or settings, and uninstalls from Windows' installed apps. Otherwise:

```bash
# Update
npx skills update image-design   # add -g for global installs
uv tool upgrade image-design

# Uninstall
npx skills remove image-design   # add -g for global installs
uv tool uninstall image-design
```

## Documentation

- [Documentation index](docs/01-index.md): All guides, feature pages, and references.
- [Getting started](docs/02-getting-started.md): Walkthrough from install to your first image.
- [CLI overview](docs/04-cli.md): Flags, exit codes, and full command directory.
- [Library overview](docs/03-library.md): Python API conventions and function directory.
- [Windows app](docs/07-windows-app.md): Desktop installer, tray icon, and updates.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup and test commands.

## License

[MIT](LICENSE).
