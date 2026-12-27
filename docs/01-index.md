# Documentation

Documentation for Image Design, an image creation and editing workspace exposed as a Python library, CLI, and MCP App.

- [Vision](00-vision.md): What Image Design is, its goals, and its principles.
- [Getting started](02-getting-started.md): Install the tool, configure providers, open the app, and make your first image.

## Features

Each feature page covers behavior, Python library API, and CLI commands for that area.

- [Designing images](features/designing-images.md): Agent-driven image creation and editing, craft skills, model selection, sessions, and steering.
- [Generating images](features/generating-images.md): Direct generation with the OpenAI API, ChatGPT, and ElevenLabs, marks, masks, animations, drafts, and request previews.
- [SVG images](features/svg-images.md): Drawing and editing vector graphics with code, budgets, checks, and raster export.
- [App](features/app.md): Browser and MCP App views, canvas markup and masks, animation playback, references, tabs, and keyboard shortcuts.
- [Image management](features/image-management.md): Listing, viewing frames, versions, importing, moving, copying, deleting, folders, relinking, and activity.
- [Workspaces](features/workspaces.md): How projects store images in `.image-design/`, supported formats, naming rules, and concurrency.
- [Providers](features/providers.md): Agent providers (Codex and Claude), intelligence models, image providers, OpenAI API key storage, and tool config.

## Interfaces and internals

- [Library overview](03-library.md): Python conventions (`image_design.lib`), error handling, function directory, and manifest/skill helpers.
- [CLI overview](04-cli.md): Help, version, shared flags, argument syntax, exit codes, and command directory.
- [MCP App reference](05-mcp-app.md): The app's MCP server tools, view-only tools, image and reference resources, and error reasons.
- [Storage](06-storage.md): Every file and directory written in a workspace, user config, user state, credential store, and temp folders.
- [Windows app](07-windows-app.md): The installer, the tray icon, and updates.

## Development

- [Contributing](../CONTRIBUTING.md): Development setup, test markers, frontend and Windows app builds, releases, and conformance checks.
