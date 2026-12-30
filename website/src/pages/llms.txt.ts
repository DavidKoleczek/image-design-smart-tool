import type { APIRoute } from "astro";
import {
  AMPLIFIER_SMART_TOOLS_URL,
  DOCS_URL,
  RELEASES_URL,
  REPO_URL,
  SEO_DESCRIPTION,
  SITE_NAME,
  absoluteUrl,
} from "../lib/site";

export const GET: APIRoute = ({ site }) => {
  const siteUrl = absoluteUrl("", site);
  const evalsUrl = absoluteUrl("evals/", site);
  const docsBase = `${REPO_URL}/blob/main/docs`;

  const body = `# ${SITE_NAME}

> ${SEO_DESCRIPTION}

Image Design is an open-source (MIT) [Amplifier Smart Tool](${AMPLIFIER_SMART_TOOLS_URL}) for creating, editing, and organizing project images with AI in one workspace. Assets, versions, references, and SVG source scripts live inside a project's \`.image-design/\` directory and can be inspected, marked up, and refined in an interactive app.

- Website: ${siteUrl}
- Evaluations (multi-provider image and SVG comparisons): ${evalsUrl}
- Repository: ${REPO_URL}
- Documentation index: ${DOCS_URL}
- Latest releases (including Windows installer): ${RELEASES_URL}

## Core capabilities

- Agent-driven image design (\`design-image\`): Coding agents inspect references, marks, and masks, apply bundled provider-specific prompting and editing skills, pick the right model across OpenAI Images API, ElevenLabs, or ChatGPT (via Codex), check drafts, and save versioned results. Follow-up requests can resume the same session.
- Code-drawn vector graphics (\`draw-svg-image\`): Agents write reproducible Python scripts that build \`.svg\` files, render and inspect them with \`resvg\`, check budgets, keep source scripts versioned with the project, and export to \`.png\`, \`.jpg\`, or \`.webp\`.
- Direct generation: Call providers directly with \`generate-openai-image\`, \`generate-elevenlabs-image\`, or \`generate-chatgpt-image\` with marks, painted masks, transparency, and multi-frame GIF support.
- Interactive app: Draw numbered markup annotations or paint masks directly on images, pin references to hold a consistent style across assets, compare versions, play GIF frames, and steer runs live. Runs in a browser (\`image-design app\`), inline in MCP App hosts (\`image-design mcp\`), or from the Windows system tray.
- Project workspaces: Images live in \`.image-design/\` with version history and SVG scripts stored in \`.image-design/.agents/\` so drawings stay reproducible in version control.

## Interfaces

- Coding agents: Agent Skill (\`npx skills add DavidKoleczek/image-design-smart-tool\`) plus MCP App server (\`image-design mcp\`) for Codex, Claude Code, and other MCP App hosts.
- Windows desktop app: Standalone installer (\`ImageDesignSetup.exe\`) bundling the CLI, Agent Skill, and tray app with automatic update checks.
- CLI: \`image-design\` (\`app\`, \`mcp\`, \`design-image\`, \`steer-image\`, \`draw-svg-image\`, \`steer-svg-image\`, \`check-svg-image\`, \`export-svg-image\`, \`generate-openai-image\`, \`generate-chatgpt-image\`, \`generate-elevenlabs-image\`, \`list-images\`, \`view-image\`, \`restore-image-version\`, \`import-images\`, \`read-image-activity\`).
- Python library: \`image_design.lib\` exposes every capability programmatically except \`mcp\`.

## Installation

Windows desktop app (recommended on Windows):

- Download \`ImageDesignSetup.exe\` from ${RELEASES_URL}

Agent Skill and CLI (Windows, macOS, Linux):

\`\`\`bash
npx skills add DavidKoleczek/image-design-smart-tool
uv tool install "image-design[all] @ git+https://github.com/DavidKoleczek/image-design-smart-tool"
\`\`\`

Python library:

\`\`\`bash
uv add "image-design[all] @ git+https://github.com/DavidKoleczek/image-design-smart-tool"
\`\`\`

## Documentation

- [Documentation index](${docsBase}/01-index.md): All guides, feature pages, and references.
- [Vision](${docsBase}/00-vision.md): Goals, workspace layout, and design principles.
- [Getting started](${docsBase}/02-getting-started.md): Install, provider setup, and first image.
- [Designing images](${docsBase}/features/designing-images.md): Agent-driven design, craft skills, model selection, sessions, and steering.
- [Generating images](${docsBase}/features/generating-images.md): Direct generation with OpenAI API, ChatGPT, and ElevenLabs, marks, masks, and animations.
- [SVG images](${docsBase}/features/svg-images.md): Drawing and editing vectors with code, budgets, checks, and raster export.
- [App](${docsBase}/features/app.md): Browser and MCP App UI, canvas markup and masks, references, and shortcuts.
- [Image management](${docsBase}/features/image-management.md): Listing, versions, importing, moving, folders, and activity.
- [Workspaces](${docsBase}/features/workspaces.md): How \`.image-design/\` stores images, metadata, and scripts.
- [Providers](${docsBase}/features/providers.md): Codex and Claude agent setup and image provider configuration.
- [CLI overview](${docsBase}/04-cli.md): Shared flags, exit codes, and command directory.
- [Library overview](${docsBase}/03-library.md): Python \`image_design.lib\` API conventions and functions.
- [MCP App reference](${docsBase}/05-mcp-app.md): MCP server tools, resources, and views.
- [Storage](${docsBase}/06-storage.md): Files written in workspaces, config, state, and credential storage.
- [Windows app](${docsBase}/07-windows-app.md): Desktop installer, tray icon, and updates.

## Common questions

- Which image providers are supported? OpenAI Images API (with an \`OPENAI_API_KEY\`), ElevenLabs (one-time MCP OAuth sign-in), and ChatGPT (via Codex signed in with ChatGPT). Code-drawn SVG (\`draw-svg-image\`) needs only a coding agent provider.
- Which agent providers are supported? OpenAI Codex (\`codex\`) and Claude Agent SDK (\`claude\`).
- Which commands work without an AI or image provider? Organizing images, importing folders, viewing images and versions, restoring versions, checking or exporting SVGs, and browsing the workspace in the app are deterministic and require no provider.
- Which platforms are supported? Windows, macOS, and Linux for the CLI, Python library, browser app, and MCP App. The standalone tray app installer is Windows-specific.
- Where can I see example outputs? The evaluations page at ${evalsUrl} compares OpenAI API, ElevenLabs, ChatGPT via Codex, and code-drawn SVG side by side across five tasks with before/after toggles, prompts, timings, and costs.
- What is the license? MIT License (free and open source).
`;

  return new Response(body, {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
    },
  });
};
