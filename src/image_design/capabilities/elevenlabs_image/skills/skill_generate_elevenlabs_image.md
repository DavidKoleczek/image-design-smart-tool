`generate-elevenlabs-image` creates or edits an image with an image model ElevenLabs serves: GPT Image 2.6, Nano Banana 3,
or Muse Image 2. It calls ElevenLabs's MCP server with the sign-in of an installed agent provider, `codex` or `claude`, and
runs no agent. It spends the ElevenLabs account's credits. A request is never retried.

It needs the `codex` or `claude` extra, and one of them signed in to ElevenLabs. `list-image-providers` says whether one
is. When none is, a person runs `image-design sign-in-image-provider` once in a terminal, which opens a browser.

A new `--name` creates the image. The name of an image that exists edits it and overwrites its file.
Every image made is kept as a version in the data directory, so `restore-image-version` can put an earlier one back.

```bash
image-design generate-elevenlabs-image "A paper-cut cactus in a terracotta pot on a cream background." --name concepts/cactus.png --model muse-image-2 --aspect-ratio 1:1
image-design generate-elevenlabs-image "Make the marked pot blue. Keep everything else unchanged." --name concepts/cactus.png --model gemini-nano-banana-3 --marks marks.json
```

```python
from image_design.lib import generate_elevenlabs_image

run = await generate_elevenlabs_image(
    prompt="A paper-cut cactus in a terracotta pot.", name="concepts/cactus.png", model="muse-image-2"
)
result = await run.result()
```

`marks.json` holds a list of marks, as for `generate-openai-image`. They are drawn on a copy of the image, which is
sent second, so with marks the references start at image 3. There is no mask.

`--draft` tries an edit without changing the image, as for `generate-openai-image`.

## Models

`image-design list-image-methods` lists every value each one takes.

- `gpt-image-2.6-sunburst`, the default, and the faster `gpt-image-2.6-flare`: aspect ratio, resolution up to 4K or an exact
  size, quality, and background. At most 10 images sent. They also make a `.gif`.
- `gemini-nano-banana-3`: aspect ratio, resolution up to 8K, background, and thinking level. At most 14 images sent.
- `muse-image-2`: aspect ratio. At most 10 images sent. It costs the least.

A higher resolution or quality costs several times as much.

## Arguments

- `PROMPT`: What to make, or what to change.
- `--name`: The image's path in `.image-design`, ending in `.png`, or in `.gif` with a GPT Image model.
- `--workspace`: The top-level directory of the user's project, whose `.image-design` holds the images. Defaults
  to the working directory.
- `--reference`: Another image to send with the prompt, such as for a style or a subject. Repeatable. Any image
  format, or an SVG; one other than PNG, JPEG, or WebP is sent as a PNG at its own size. The most a model takes counts
  the image being edited and its marked copy.
- `--marks`: A JSON file of marks to draw on a copy of the image being edited.
- `--version`: The version to edit, such as `v2`. Defaults to the one in the image's file.
- `--frame`: When the image being edited is an animation, the frame to send, from 0. Defaults to the first.
- `--model`: One of the models above.
- `--aspect-ratio`: Such as `3:2`, or `auto`. An edit keeps the image's shape by default, and for a new image the model
  chooses.
- `--resolution`: `1K`, `2K`, `4K`, or `8K`. An edit defaults to the one nearest the image's size.
- `--size`: `WIDTHxHEIGHT`, in multiples of 16, in place of the two above. Only for a GPT Image model, and not for a `.gif`.
- `--quality`: `low`, `medium`, `high`, the default, `xhigh`, or `max`.
- `--background`: `transparent`, `opaque`, or `auto`.
- `--thinking-level`: How much Nano Banana 3 plans the image: `minimal`, `medium`, the default, or `high`.
- `--frames`, `--frame-ms`: For a `.gif`, 2, 3, 4, 5, 6, 8, 9, 12, or 16 frames, each shown for 20 to 2000 ms. An edit of a
  `.gif` keeps the image's own, as near as the model makes them.
- `--new-flow`: Make a new flow in ElevenLabs for the workspace's images from this one on.
- `--timeout-seconds`: How long the request may take. Defaults to 600. ElevenLabs goes on making an image it started, and
  charges for it.
- `--origin`: Who asked, such as `app`.
- `--detach`: Leave the run going in a process of its own once it is sent. Stop it with `image-design cancel-image`.
- `--draft`: Edit `--version`, or the version in the image's file, and save the result as a draft instead of a version.
- `--json`: Print each event of the run as a line of JSON instead of text.

## In ElevenLabs

The workspace's images are made on one flow in the ElevenLabs account, named after the workspace's folder. Each image has
one node there, which keeps every image made for it, fed by the images its last call sent. The flow is made with the
first image, and again when it was deleted in ElevenLabs.

## Result

The path of the image's file, or with `--draft` the path of the draft. Progress goes to stderr, with a link to the image's
node. The command exits 0 when the run is done and 1 when it failed, timed out, or was cancelled. Ctrl+C cancels it.

```
.image-design/concepts/cactus.png
```

With `--json`, each event is a line of JSON: `started`, a `sent` whose data has the `node_url`, a `version` for the image
kept or a `draft` for a draft, and last `finished` or `failed`, whose `data` is the result. Its `usage` has the `credits`
the image was priced at, and their `cost` in US dollars, before any discount ElevenLabs applies.
