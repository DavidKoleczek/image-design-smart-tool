from image_design.intelligence.interface import installed
from image_design.schemas import (
    AGENT_PROVIDERS,
    DEFAULT_INTELLIGENCE_MODELS,
    DEFAULT_REASONING_EFFORT,
    INTELLIGENCE_MODELS,
    IntelligenceChoice,
    IntelligenceModels,
)


def list_intelligence_models() -> IntelligenceModels:
    """The models of the installed agent providers, and the default."""
    # The one `resolve_agent_provider` picks when given none, or the first in order when none is installed.
    provider = next((candidate for candidate in AGENT_PROVIDERS if installed(candidate)), AGENT_PROVIDERS[0])
    return IntelligenceModels(
        models=[model for model in INTELLIGENCE_MODELS if installed(model.agent_provider)],
        default=IntelligenceChoice(
            agent_provider=provider,
            model=DEFAULT_INTELLIGENCE_MODELS[provider],
            reasoning_effort=DEFAULT_REASONING_EFFORT,
        ),
    )


def describe(listing: IntelligenceModels) -> str:
    """The listing as text: the default as flags, then one model per line, in far fewer tokens than JSON."""
    default = listing.default
    flags = f"--agent-provider {default.agent_provider} --model {default.model}"
    lines = [f"Default: {flags} --reasoning-effort {default.reasoning_effort}", ""]
    for model in listing.models:
        vision = "; vision" if model.vision else ""
        lines.append(
            f"- {model.agent_provider} {model.id} ({model.label}): {', '.join(model.reasoning_efforts)}{vision}"
        )
    if not listing.models:
        lines.append("No agent provider is installed, so no models are listed.")
    return "\n".join(lines)
