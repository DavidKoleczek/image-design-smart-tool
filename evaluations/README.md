# Evaluations

Run from the repository root with the `website` branch mounted at `site/`. List available models with `uv run image-design list-image-methods` and `uv run image-design list-intelligence-models`.

Pass `--check` to validate inputs and model selection offline. Without it, each command invokes the configured provider.

```bash
uv run site/evaluations/run.py 01-movies-on-the-pier --method openai --model gpt-image-2.6-flare
uv run site/evaluations/run.py 02-pottery-shop-photo --method elevenlabs --model gemini-nano-banana-3
uv run site/evaluations/run.py 03-king-of-the-road --method chatgpt
uv run site/evaluations/run.py 04-camper-van-sticker --method svg --model gpt-6.3-astra --reasoning-effort low
uv run site/evaluations/run.py 05-pushpin --method svg --model claude-opus-5-6 --reasoning-effort high
```

Add `--agent-model <model> --reasoning-effort <effort>` to a PNG command to have a design agent direct the image provider. Without it, the prompt is sent directly.

## Tasks

Each `.toml` file in `tasks/` defines one task:

- PNG tasks run with an image provider. A `[budgets]` section adds an SVG variant using the same prompts.
- Each run executes in a fresh temporary workspace. Seeds are imported before the first call; references attach only to the call that lists them. Input files live in `tasks/assets/` (see `tasks/assets/README.md`).
- Calls run sequentially. Edits build on the previous call's output or the seed. SVG runs on a PNG seed use it as a reference for the initial `draw` call.

## Results

Results are written to `results/<task>/<slug>/` containing:

- The final image (plus a `.png` preview for SVG runs).
- `stages/` with the raster output of earlier calls for multi-step comparisons.
- `result.json` with prompts, relative paths, timings, usage, and tool version.

Re-running a combination replaces its result only after all calls and local-path privacy checks succeed.
