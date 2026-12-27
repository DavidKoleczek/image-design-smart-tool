`config` shows your defaults for the tool, or changes those given and leaves the rest as they are. They are the same
in every workspace, kept in `config.json` in `image-design` in your config folder, and the app's Settings change them
too.

- `design_image_models`: the image models `design-image` picks from, in order, each at its image provider. The first that
  fits its `--image-provider` and `--image-model`, whose provider is set up, and that makes the image's format is picked,
  so a `.gif` passes over `chatgpt`, which makes only a `.png`. Those left out follow in the tool's own order: OpenAI's
  models, then `chatgpt`, then ElevenLabs's. `list-image-methods` shows the whole order and the model it picks now.

```bash
image-design config
image-design config --design-image-models elevenlabs/muse-image-2,openai/gpt-image-2.6-sunburst,chatgpt
image-design config --design-image-models ""
```

```python
from image_design.lib import read_config, update_config

config = read_config()
config = update_config(design_image_models=["elevenlabs/muse-image-2", "chatgpt"])
```

## Arguments

- `--design-image-models` (library: `design_image_models`): the image models, comma separated, each as
  `provider/model`, or `chatgpt`. An empty list goes back to the tool's own order. Omit it to leave the order as it is.
- `--json` (library: the `ImageDesignConfig` returned): the config as JSON instead of text.

## Result

Where the config is kept, then each default.

```
Kept in C:\Users\you\AppData\Roaming\image-design\config.json
- design_image_models: elevenlabs/muse-image-2, openai/gpt-image-2.6-sunburst, chatgpt
```
