# Getting started

Install Image Design, configure the providers you need, and open the app or make your first image.

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- [Node.js](https://nodejs.org/), for installing the Agent Skill with `npx skills`
- For agentic capabilities (`design-image`, `draw-svg-image`, and `generate-chatgpt-image`), at least one agent provider:
  - `codex`: the [Codex CLI](https://github.com/openai/codex) signed in with ChatGPT or an API key. See [authentication](https://developers.openai.com/codex/auth). `generate-chatgpt-image` requires a ChatGPT sign-in.
  - `claude`: `ANTHROPIC_API_KEY` or another supported [Claude Agent SDK authentication](https://code.claude.com/docs/en/agent-sdk/quickstart) method.
- At least one image provider (not needed for `draw-svg-image` or workspace management):
  - OpenAI API: an `OPENAI_API_KEY` from the [OpenAI API](https://platform.openai.com/api-keys), set in the environment or saved through the app or library.
  - ChatGPT: the `codex` extra signed in with ChatGPT.
  - ElevenLabs: an [ElevenLabs](https://elevenlabs.io) account signed in once through ElevenLabs's hosted [MCP server](https://elevenlabs.io/docs/eleven-api/resources/mcp-server).

Listing, viewing, organizing, importing, exporting SVGs, and checking SVGs need no agent provider or image provider.

## Install

On Windows, the [Windows app](07-windows-app.md) installs everything below.

1. Install the CLI with the extras you want (`all`, `codex`, `claude`, or `openai`), or with no extra for deterministic features only:

   ```bash
   uv tool install "image-design[all] @ git+https://github.com/DavidKoleczek/image-design-smart-tool"
   ```

1. Optionally install the Agent Skill so coding agents know how to drive the tool:

   ```bash
   npx skills add DavidKoleczek/image-design-smart-tool
   ```

1. To use Image Design as a Python library in a project, add it as a dependency:

   ```bash
   uv add "image-design[all] @ git+https://github.com/DavidKoleczek/image-design-smart-tool"
   ```

## Check providers and sign in

1. Verify the installation and inspect available methods:

   ```bash
   image-design manifest
   image-design list-image-methods
   ```

1. Verify which agent providers are installed and signed in:

   ```bash
   image-design list-agent-providers
   ```

1. Check which image providers are ready from this machine:

   ```bash
   image-design list-image-providers
   ```

1. If you use ElevenLabs, sign an agent provider in. It opens a browser once, and the sign-in holds in every workspace:

   ```bash
   image-design sign-in-image-provider
   ```

1. If you use the OpenAI API, set `OPENAI_API_KEY` in your environment or enter it in the app's Settings menu to store it in your operating system's credential store.

See [Providers](features/providers.md) for model choices, provider defaults, and configuration.

## Open the app

Start the app in a browser from any directory:

```bash
image-design app --workspace /path/to/project
```

Omit `--workspace` to reopen the last workspace, or pick one inside the app. See [App](features/app.md) for serving the app in the background or as an MCP App.

## Make your first image

Run `design-image` from your project directory. An agent plans the call, invokes your configured image provider, and saves the image into `.image-design/`:

```bash
image-design design-image "A paper-cut cactus in a terracotta pot on a cream background." --name concepts/cactus.png
```

To revise the image in the same agent session, pass `--resume-session true`:

```bash
image-design design-image "Less detail, and keep the shading." --name concepts/cactus.png --resume-session true
```

To draw a vector graphic in code instead, run `draw-svg-image`:

```bash
image-design draw-svg-image "A flat vector sailboat on calm water at sunset. No text." --name sailboat.svg
```

## Next steps

- Learn how projects store images and versions in [Workspaces](features/workspaces.md).
- Explore [Designing images](features/designing-images.md), [Generating images](features/generating-images.md), and [SVG images](features/svg-images.md).
- Browse the [CLI overview](04-cli.md) or [Library overview](03-library.md).
