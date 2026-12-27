# CLI overview

The `image-design` CLI is a thin wrapper over the [Python library](03-library.md): one command per capability, using dashes in place of underscores for command and option names.

## Help and version

```text
image-design --version          print distribution name and installed version (-V)
image-design -h                 terse summary of commands
image-design --help             the tool's skill (same output as lib.skill())
image-design <command> -h       terse summary of one command
image-design <command> --help   that command's skill (same output as lib.skill("<command>"))
```

## Conventions

- `--workspace <dir>`: Available on every command that operates on a workspace. Defaults to the current working directory (except `app`, which defaults to the last opened workspace).
- `--name`: Image or folder path inside `.image-design/` using forward slashes, such as `concepts/cactus.png`.
- `--json`: Prints structured JSON to stdout instead of plain text. For streaming generation and agent commands, prints one JSON event line per event instead of stderr progress.
- `prompt` on generation and drawing commands is positional; every other parameter is an option of the same name.
- `intelligence` is Python-only and not available from the CLI.
- Exit codes: `0` on success, `1` when the library raises `ImageDesignError` (message printed to stderr) or a run fails, times out, or is cancelled, and `2` for invalid CLI syntax.
- Pressing `Ctrl+C` while a foreground run is working cancels that run.

### Argument formatting

A few Python parameter types use dedicated CLI formats:

- `paths` (`import-images`): One or more positional file or folder paths.
- `references`: Repeat `--reference <path>` for each file.
- `drafts` (`add-image-version`): Repeat `--draft <run-id>` for each draft.
- `likely` (`relink-images`): Repeat `--likely <name>` for each image.
- `marks`: Pass `--marks <path>` pointing to a JSON file containing a list of `Mark` objects.
- `size` and `canvas`: Width and height joined by `x`, such as `--size 1024x1024` or `--canvas 512x512`.
- `max_bytes` (`draw-svg-image`) and `timeout_seconds` (`design-image`, `draw-svg-image`): A positive integer, or `none` for no limit.
- `resume_session`: `true`, `false`, or an explicit session ID.
- `design_image_models` (`config`): Comma-separated choices as `provider/model` or `chatgpt`, or `""` for the tool's own order.

## Commands

Full flags, output formats, and command-specific exit codes live on each feature page:

- [Designing images](features/designing-images.md#cli): `design-image`, `steer-image`.
- [Generating images](features/generating-images.md#cli): `generate-openai-image`, `generate-chatgpt-image`, `generate-elevenlabs-image`.
- [SVG images](features/svg-images.md#cli): `draw-svg-image`, `steer-svg-image`, `check-svg-image`, `export-svg-image`.
- [App](features/app.md#cli): `app`, `mcp`.
- [Image management](features/image-management.md#cli): `list-images`, `view-image`, `restore-image-version`, `add-image-version`, `move-image`, `copy-image`, `import-image`, `import-images`, `delete-image`, `create-folder`, `move-folder`, `delete-folder`, `relink-images`, `cancel-image`, `read-image-activity`, `list-image-methods`.
- [Providers](features/providers.md#cli): `list-agent-providers`, `list-intelligence-models`, `list-image-providers`, `sign-in-image-provider`, `config`.

## Metadata

### `manifest`

Prints the tool's `SMART_TOOL.md` manifest as JSON.

```bash
image-design manifest
```
