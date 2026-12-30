# Contributing to Image Design

## Development Setup

### Prerequisites

Install:

- [Git](https://git-scm.com/)
- [uv](https://docs.astral.sh/uv/getting-started/installation/): Manages Python environments
- [prek](https://github.com/j178/prek): Used for precommit hooks. Recommended to install through PyPI/uv with `uv tool install prek`. Use `uv tool upgrade prek` to update it.
- [Node.js](https://nodejs.org/) 22+ and [pnpm](https://pnpm.io/installation)
- [Rust](https://rustup.rs/), optional for the Windows app.
- [Codex CLI](https://github.com/openai/codex) [signed in](https://developers.openai.com/codex/auth) with ChatGPT or an API key, for intelligent features through the `codex` agent provider.
- [`ANTHROPIC_API_KEY` or a cloud provider's credentials](https://code.claude.com/docs/en/agent-sdk/quickstart), for intelligent features through the `claude` agent provider.
- An [`OPENAI_API_KEY`](https://platform.openai.com/api-keys), only to try `generate-openai-image` for real. The tests fake the Images API. Put it in a `.env` at the repository root, which is gitignored, and load it with `uv run --env-file .env image-design ...`.
- An [ElevenLabs](https://elevenlabs.io) account for using the MCP to generate images.

### Initial Setup

1. Clone this repository and change into it.

2. Run the development installation script:

   ```bash
   uv run setup-for-dev.py
   ```

   Pass `--no-website` to skip the website worktree and its dependencies.

### Essential Development Commands

*Commands should be run from the repository root, unless otherwise specified.*

#### Precommit hooks

Setup precommit hooks:

```bash
prek install --allow-missing-config
```

Run precommit hooks manually:

```bash
prek run --all-files
```

#### Python Library Development

Create uv virtual environment and install dependencies:

```bash
uv sync --frozen --all-extras --all-groups
```

To update dependencies and the lock file:

```bash
uv sync -U --all-extras --all-groups
```

Lint code:

```bash
uv run ruff check --fix --config pyproject.toml
```

Format code (also formats code blocks in .md files):

```bash
uv run ruff format --config pyproject.toml
```

Type check:

```bash
uv run ty check .
```

Run tests:

```bash
uv run pytest
```

They run in parallel. A new test that starts a process or waits out real time gets a marker registered in `pyproject.toml` with the code it covers, and that marker goes in the `-m "not (...)"` of `addopts`, so it runs only when named:

```bash
uv run pytest -m <marker>              # one marker's tests
uv run pytest -m ""                    # every test
uv run pytest -n 0 tests/test_skill.py # in one process, as for a debugger
```

#### App Development

`app/` holds the app's frontend, Vite, TypeScript, React, and Tailwind, in two builds:

- The MCP App view, entry `mcp_app.html`, compiled to the single file `src/image_design/capabilities/app/static/view/mcp_app.html`, which hosts load as one resource.
- The browser host page and its sandbox proxy, plain TS in `app/host/`, compiled to `src/image_design/capabilities/app/static/host/`. They render the view the way any MCP Apps host does, for agents that can't embed it.

Both are vendored, so the tool installs and runs with no Node present.
The `app-lint`, `app-format`, `app-typecheck`, and `app-build` precommit hooks each run one step through `uv run build-app.py` whenever `app/` changes: with pnpm present it installs and runs that step; without pnpm it says so and passes.

Install dependencies (also done by `setup-for-dev.py` when pnpm is present):

```bash
pnpm --dir app install --frozen-lockfile
```

Serve the app on its own, then rebuild whichever side changed and reload the browser, since the server reads both on every request:

```bash
uv run image-design app --port 5199

# Host page or sandbox
pnpm --dir app build

# View
pnpm --dir app build:view
```

Lint, format, and type check:

```bash
pnpm --dir app check
```

Check and compile both into the package, then commit them:

```bash
uv run build-app.py
```

#### Windows App

`windows/` holds the Windows installer and app described in [docs/07-windows-app.md](docs/07-windows-app.md).

Format, lint, test, and build `windows/target/release/ImageDesignSetup.exe`:

```bash
uv run build-windows.py
```

To try the exe without installing anything for real, use `--sandbox` and everything will be installed into that folder instead. The registry entries go to `HKCU\Software\ImageDesignSandbox`, which Windows ignores. uv's cache and Pythons are shared with the machine, so the tool isn't downloaded again. In a sandbox the tool keeps no OpenAI API key, since the platform's credential store is the machine's; `OPENAI_API_KEY` in the environment is still used.

```powershell
# Open setup
windows\target\release\ImageDesignSetup.exe --sandbox temp\windows-sandbox
# Or install without the window. `| Out-Host` makes PowerShell wait for the exe and show what it prints
windows\target\release\ImageDesignSetup.exe --sandbox temp\windows-sandbox --install --workspace temp\windows-sandbox\workspace --desktop-shortcut | Out-Host
# Open the app, which stays in the tray until Quit
temp\windows-sandbox\install\ImageDesign.exe --sandbox temp\windows-sandbox
# Uninstall
windows\target\release\ImageDesignSetup.exe --sandbox temp\windows-sandbox --uninstall --quiet | Out-Host
```

Without `--sandbox`, the same commands install and uninstall for real.

The app looks for a newer version on GitHub. To try an update in the sandbox, set `IMAGE_DESIGN_SANDBOX_RELEASE` to an address that answers as GitHub's API does for a repository's latest release. It is read only in a sandbox.

In VS Code, the `Windows app (sandbox)` launch configuration debugs setup in the sandbox, and `Windows app tray (sandbox)` debugs the app once it is installed there.

#### Website and evaluations

The website (`site/website/`) and evaluations (`site/evaluations/`) live on the orphan `website` branch rather than `main`, keeping evaluation media and website assets out of tool installs. `uv run setup-for-dev.py` mounts `website` as a gitignored worktree at `site/`.

`site/website/` is a standalone [Astro](https://docs.astro.build) site for GitHub Pages. Use its npm scripts rather than invoking `astro` directly:

```bash
pnpm --dir site/website install --frozen-lockfile

# Serve locally at http://localhost:4321/image-design-smart-tool/
pnpm --dir site/website dev

# Build to site/website/dist/ and preview
pnpm --dir site/website build
pnpm --dir site/website preview
```

Pushing to the `website` branch builds and deploys `website/dist/` via `site/.github/workflows/website.yml` (with GitHub Pages source set to GitHub Actions and `website` allowed in the `github-pages` environment).

Run evaluations from the repository root so `uv` uses this checkout's library. Pass `--check` to validate a task, its inputs, and the model offline:

```bash
uv run site/evaluations/run.py 01-movies-on-the-pier --method openai --model gpt-image-2.6-flare --check
uv run site/evaluations/run.py 04-camper-van-sticker --method svg --model gpt-6.3-astra --reasoning-effort low --check
```

See `site/evaluations/README.md` for methods, task format, and results. Commit and push website or evaluation changes from `site/` so they go to the `website` branch.

#### Releases

A release is made when the version changes on main. Bump it, set the same version in `src/image_design/SMART_TOOL.md` and in `metadata.version` of `skills/image-design/SKILL.md`, commit those with `pyproject.toml` and `uv.lock`, and push:

```bash
uv version --bump patch
```

The Release workflow checks that `uv.lock` and the app's committed build are current, builds `ImageDesignSetup.exe`, and publishes it as the release `v<version>`. It doesn't run the tests or the other checks, so run those before pushing. Installed apps offer the update within a day.

#### Dependencies

`.agents/skills/dependency-update/SKILL.md` updates the Python, app, and Windows app dependencies, the pnpm the app pins, and the release workflow's actions, within their cooldown and caps. Ask an agent to run the dependency-update skill. It is marked internal, so `npx skills add` leaves it out for people installing the tool's skill.

#### References

`reference/` holds gitignored clones of the repositories worth reading while developing this tool. `uv run setup-for-dev.py` clones any that are missing and moves the rest to the latest commit of their branch, keeping local edits. It also downloads ElevenLabs' documentation into `reference/elevenlabs/docs/` when it is missing.

Update only the references, which takes a few minutes:

```bash
# Add `repos` or `docs` to only update that
uv run setup-for-dev.py --update
```

#### Conformance

Run the spec's [conformance kit](https://github.com/microsoft/amplifier-smart-tools/tree/main/conformance) against this repository.
The outer `uv run` puts this project's `image-design` on `PATH` for the kit to invoke; the inner one runs the kit with its own inline dependencies:

```bash
uv run -- uv run --no-project https://raw.githubusercontent.com/microsoft/amplifier-smart-tools/main/conformance/run.py .
```
