`list-image-methods` lists the ways of making an image, whether each is set up on this machine, and what each
takes. A method is set up when what it needs is installed and, for the OpenAI API, its key is set. Sign-ins are checked
when a request is sent, and by `list-image-providers`.

```bash
image-design list-image-methods
image-design list-image-methods --json
```

```python
from image_design.lib import list_image_methods

methods = list_image_methods()
```

## Arguments

- `--json` (library: the `ImageMethods` returned): the methods as JSON instead of text.

## Result

One block per method, named by its command: `ready`, or what to set up, then what it takes.

```
generate-openai-image: ready
- Names end in: .png, .jpg, .webp, .gif
- Models: gpt-image-2.6-sunburst (default), gpt-image-2.6-flare
- Sizes: each side a multiple of 16, at most 3840; 655,360 to 8,294,400 pixels; the long side at most 3 times the short side
- Qualities: low, medium, high, xhigh, max, auto
- Complexities: low, medium, high
- Backgrounds: transparent, opaque, auto
- At most 16 images sent and 3 previews
- A .gif: 2 to 16 frames of 20 to 2000 ms

generate-chatgpt-image: ready
- Names end in: .png
- Codex models: gpt-6.3-astra (default), gpt-6.2-sol, gpt-6.2-astra, gpt-6.1-sol, gpt-6.1-terra, gpt-6-astra
- Reasoning effort: medium by default
- At most 5 images sent

generate-elevenlabs-image: ready
- Names end in: .png, .gif
- gpt-image-2.6-sunburst (default): aspect_ratio auto, 1:1, ...; resolution 1K, 2K, 4K; quality low, medium, high, xhigh, max; background transparent, opaque, auto; or an exact size; at most 10 images sent; a .gif of 2, 3, 4, 5, 6, 8, 9, 12, 16 frames of 20 to 2000 ms
- gpt-image-2.6-flare: ...
- gemini-nano-banana-3: ...
- muse-image-2: aspect_ratio auto, 21:9, 16:9, 3:2, 4:3, 5:4, 1:1, 4:5, 3:4, 2:3, 9:16; at most 10 images sent

draw-svg-image: ready
- Names end in: .svg
- Agent: --agent-provider codex --model gpt-6.3-astra --reasoning-effort high by default; `image-design list-intelligence-models` lists the others
- Canvas: 512x512 by default
- Exports to: .png, .jpg, .webp

design-image: ready
- Names end in: .png, .jpg, .webp, .gif
- Agent: --agent-provider codex --model gpt-6.3-astra --reasoning-effort high by default; `image-design list-intelligence-models` lists the others
- Image model: --image-provider openai --image-model gpt-image-2.6-sunburst by default
- Image models, the first set up picked when none is: openai/gpt-image-2.6-sunburst, openai/gpt-image-2.6-flare, chatgpt, elevenlabs/gpt-image-2.6-sunburst, ...; `image-design config` changes the order
```
