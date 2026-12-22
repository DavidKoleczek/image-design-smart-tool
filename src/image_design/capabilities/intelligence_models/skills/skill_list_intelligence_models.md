`list-intelligence-models` lists the models that are available for agentic capabilities.
Pass your choice to an agentic capability as `--agent-provider`, `--model`, and `--reasoning-effort`.
For long tasks, GPT-6.3 Astra also takes `--reasoning-effort persistent`.

```bash
image-design list-intelligence-models
image-design list-intelligence-models --json
```

```python
from image_design.lib import list_intelligence_models

print(list_intelligence_models(structured=True))
```

An agentic capability also takes any other model the agent provider knows by name, with any
reasoning effort that agent provider has.

## Arguments

- `--json` (library: `structured=True`): the listing as JSON (library: `IntelligenceModels`)
  instead of one model per line. Off by default.

## Result

The default a capability runs with, as the flags to pass, then one line per model: its agent
provider, its ID (pass it as `--model`), its label, the reasoning efforts it takes, and `vision`
when it can be shown images.

```
Default: --agent-provider codex --model gpt-6.3-astra --reasoning-effort high

- codex gpt-6.3-astra (GPT-6.3 Astra): low, medium, high, xhigh, max, ultra, persistent; vision
- codex gpt-6.2-sol (GPT-6.2 Sol): low, medium, high, xhigh, max, ultra; vision
- codex gpt-6.2-astra (GPT-6.2 Astra): low, medium, high, xhigh, max, ultra; vision
- codex gpt-6.1-sol (GPT-6.1 Sol): low, medium, high, xhigh, max, ultra; vision
- codex gpt-6.1-terra (GPT-6.1 Terra): low, medium, high, xhigh, max, ultra; vision
- codex gpt-6-astra (GPT-6 Astra): low, medium, high, xhigh, max, ultra; vision
- claude claude-opus-5-6 (Claude Opus 5.6): low, medium, high, xhigh, max; vision
- claude claude-opus-5-5 (Claude Opus 5.5): low, medium, high, xhigh, max; vision
- claude claude-sonnet-5-6 (Claude Sonnet 5.6): low, medium, high, xhigh, max; vision
- claude claude-sonnet-5-5 (Claude Sonnet 5.5): low, medium, high, xhigh, max; vision
- claude claude-fable-5-2 (Claude Fable 5.2): low, medium, high, xhigh, max; vision
```
