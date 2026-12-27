`sign-in-image-provider` signs an agent provider in to ElevenLabs, which `generate-elevenlabs-image` needs. It opens a
browser and waits for the person to sign in, so ask the person to run it in a terminal rather than running it yourself.

Once is enough, for every workspace and with any one agent provider. The agent provider keeps the sign-in, and no API key is
involved. Images then spend the credits of the ElevenLabs workspace the person picks.

```bash
image-design sign-in-image-provider
image-design sign-in-image-provider --agent-provider claude
```

```python
from image_design.lib import sign_in_image_provider

sign_in_image_provider(agent_provider="claude")
```

## Arguments

- `--image-provider`: `elevenlabs`, the default and the only one signed in to this way. `generate-openai-image` takes an API
  key, and `generate-chatgpt-image` uses the sign-in of `codex login`.
- `--agent-provider`: `codex` or `claude`, which keeps the sign-in. Defaults to the first installed.

## Result

Which agent provider was signed in. The command exits 1 when it was not.

```
codex is signed in to elevenlabs.
```
