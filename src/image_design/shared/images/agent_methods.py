"""Agent provider setup shared by agentic image methods: what providers are installed and which is the default."""

from typing import NamedTuple

from image_design.intelligence.interface import installed, resolve_agent_provider
from image_design.schemas import (
    AGENT_PROVIDERS,
    DEFAULT_INTELLIGENCE_MODELS,
    DEFAULT_REASONING_EFFORT,
    INTELLIGENCE_MODELS,
    ImageDesignError,
    IntelligenceChoice,
    IntelligenceModel,
)


class AgentSetup(NamedTuple):
    """Whether an agent provider is installed, the models available on them, and the default choice."""

    problem: str | None
    models: list[IntelligenceModel]
    default: IntelligenceChoice


def agent_setup() -> AgentSetup:
    """Resolve the default agent provider and installed models for an agentic method."""
    # Without one installed, the default names the first, which is the one a request would ask to be installed.
    provider = AGENT_PROVIDERS[0]
    try:
        provider = resolve_agent_provider()
        problem = None
    except ImageDesignError as error:
        problem = str(error)
    return AgentSetup(
        problem=problem,
        models=[model for model in INTELLIGENCE_MODELS if installed(model.agent_provider)],
        default=IntelligenceChoice(
            agent_provider=provider,
            model=DEFAULT_INTELLIGENCE_MODELS[provider],
            reasoning_effort=DEFAULT_REASONING_EFFORT,
        ),
    )
