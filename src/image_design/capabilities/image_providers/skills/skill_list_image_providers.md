`list-image-providers` says which image providers an image can be made at from this machine, and what sets up the others.
It asks each installed agent provider's runtime, so it takes a few seconds. `list-image-methods` has what each one's image
models take.

- `openai`: The OpenAI API, for `generate-openai-image`. It needs an API key.
- `chatgpt`: The image generation built into Codex, for `generate-chatgpt-image`. It needs Codex signed in with ChatGPT.
- `elevenlabs`: ElevenLabs, for `generate-elevenlabs-image`. It needs any one agent provider signed in to it.

```bash
image-design list-image-providers
image-design list-image-providers --json
```

```python
from image_design.lib import list_image_providers

[(status.image_provider, status.ready) for status in list_image_providers().image_providers]
```

## Arguments

- `--json` (library: the `ImageProviders` returned): the image providers as JSON instead of text.

## Result

One line per image provider: `ready`, or what to set up. Under it, how each agent provider that reaches it stands.

```
- openai: ready
- chatgpt: ready
  - codex: signed in
- elevenlabs: ready
  - codex: signed in
  - claude: not signed in. Run image-design sign-in-image-provider --image-provider elevenlabs --agent-provider claude
```
