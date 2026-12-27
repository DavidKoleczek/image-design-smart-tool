# Library overview

Every capability of Image Design lives in `image_design.lib`. The CLI and the stdio MCP adapter (`image_design.adapters.mcp`) are thin wrappers over it.

## Conventions

- `workspace: Path | None = None`: Accepted by every function that works on project images. Defaults to the current working directory (except `app_server`, which defaults to the last opened workspace). Passing a path to `.image-design` resolves to its parent workspace. See [Workspaces](features/workspaces.md).
- `ImageDesignError` (from `image_design.schemas`): Raised on recoverable failures with a message naming the cause and remedy, a stable `reason: str | None` attribute, and an optional `image: str | None` naming the affected image. A workspace path that is not a directory raises `no-such-workspace`.
- `NotGiven` / `NOT_GIVEN` (from `image_design.schemas`): Sentinel distinguishing an omitted parameter (keep existing value) from `None` (clear or remove the limit), used on `draw_svg_image` budgets (`canvas`, `max_bytes`).

## Capabilities

Detailed signatures, return types, and behavior live on each feature page:

- [Designing images](features/designing-images.md#python-api): `design_image`, `DesignRun`, `steer_image`.
- [Generating images](features/generating-images.md#python-api): `generate_openai_image`, `generate_chatgpt_image`, `generate_elevenlabs_image`, `preview_openai_image_request`, `preview_chatgpt_image_request`, `preview_elevenlabs_image_request`, `ImageRun`, `Mark`, `ImageRequestPreview`, `stopped_by_signals`.
- [SVG images](features/svg-images.md#python-api): `draw_svg_image`, `SvgRun`, `steer_svg_image`, `check_svg_image`, `export_svg_image`.
- [App](features/app.md#python-api): `app_server`, `AppServer`, `app_view`, and `image_design.adapters.mcp.run_stdio`.
- [Image management](features/image-management.md#python-api): `list_images`, `view_image`, `restore_image_version`, `add_image_version`, `move_image`, `copy_image`, `import_image`, `import_images`, `delete_image`, `create_folder`, `move_folder`, `delete_folder`, `relink_images`, `cancel_image`, `read_image_activity`, `list_image_methods`.
- [Providers](features/providers.md#python-api): `list_agent_providers`, `list_intelligence_models`, `list_image_providers`, `sign_in_image_provider`, `openai_api_key_status`, `save_openai_api_key`, `clear_openai_api_key`, `read_config`, `update_config`, `config_path`.

## Manifest, skill, and version

Smart Tool metadata and self-documentation helpers in `image_design.lib`:

```python
def load_manifest() -> Manifest: ...
def skill(capability: str | None = None) -> str: ...
def version() -> str: ...
```

- `load_manifest` parses the packaged `SMART_TOOL.md` into `Manifest` (`smart_tool_format`, `name`, `version`, `description`, `use_cases`, `platforms`, `requires`, and Markdown `body`).
- `skill` returns the rendered tool skill (manifest body, `requires` prerequisites, capability list, package path, repository URL, and version), or one capability's skill when `capability` is named. Raises `ImageDesignError` for unknown names.
- `version` returns the installed package version string from package metadata.

Capabilities are registered in `CAPABILITIES` in `image_design.core.skill` as `Capability` named tuples:

```python
class Capability(NamedTuple):
    name: str
    summary: str
    model_backed: bool
    skill: str
    resources: tuple[str, ...] = ()
```

- `name` and `summary`: Command name and one-line summary in the tool's capability list.
- `model_backed`: Whether the capability calls an AI model (`model-backed` vs `deterministic`).
- `skill`: Package-relative path to the capability's Markdown skill body (without frontmatter, title, or kind line).
- `resources`: Package-relative paths listed under `<skill_resources>` when non-empty.
