"""Core errors, manifest/skill models, intelligence provider/model constants, and sentinel types."""

from enum import Enum
from typing import Literal, NamedTuple, get_args

from pydantic import BaseModel, Field

ReasoningEffort = Literal["low", "medium", "high", "xhigh", "max", "ultra", "persistent"]
AgentProvider = Literal["codex", "claude"]
# Also the order an agent provider is picked in when none is named.
AGENT_PROVIDERS: tuple[AgentProvider, ...] = ("codex", "claude")

DEFAULT_INTELLIGENCE_MODELS: dict[AgentProvider, str] = {
    "codex": "gpt-6.3-astra",
    "claude": "claude-opus-5-6",
}
DEFAULT_REASONING_EFFORT: ReasoningEffort = "high"
REASONING_EFFORTS: tuple[ReasoningEffort, ...] = get_args(ReasoningEffort)
CODEX_EFFORTS_WITHOUT_PERSISTENT = tuple(effort for effort in REASONING_EFFORTS if effort != "persistent")
# The reasoning efforts each agent provider takes, for a model the tool does not list.
PROVIDER_REASONING_EFFORTS: dict[AgentProvider, tuple[ReasoningEffort, ...]] = {
    "codex": REASONING_EFFORTS,
    "claude": ("low", "medium", "high", "xhigh", "max"),
}

SEMVER_PATTERN = r"^\d+\.\d+\.\d+$"
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class NotGiven(Enum):
    """A parameter left out, so it keeps the value it had; None, by contrast, sets no value."""

    NOT_GIVEN = "NOT_GIVEN"


NOT_GIVEN = NotGiven.NOT_GIVEN


class ImageDesignError(Exception):
    """Raised for any failure the library can name and explain how to fix.

    `reason` is a stable name for the failure, for code that acts on it, and `image` the image it concerns.
    """

    def __init__(self, message: str, reason: str | None = None, image: str | None = None) -> None:
        super().__init__(message)
        self.reason = reason
        self.image = image


class ManifestRequirement(BaseModel):
    """One environment prerequisite; `install` references documentation, never a command."""

    name: str
    purpose: str
    install: str
    optional: bool = False


class Manifest(BaseModel):
    """The structured form of SMART_TOOL.md."""

    smart_tool_format: int
    name: str = Field(pattern=SLUG_PATTERN)
    version: str = Field(pattern=SEMVER_PATTERN)
    description: str
    use_cases: list[str]
    platforms: list[str]
    requires: list[ManifestRequirement] = Field(default_factory=list)
    body: str = Field(description="The Markdown below the frontmatter: the skill `--help` renders")


class Capability(NamedTuple):
    """One capability of the tool: its line in the skill's capability list and its own skill."""

    name: str
    summary: str
    model_backed: bool
    skill: str
    resources: tuple[str, ...] = ()


class IntelligenceModel(BaseModel):
    """One AI model an agentic capability can run on, and the reasoning efforts it takes."""

    agent_provider: AgentProvider
    id: str = Field(description="The agent provider's own model ID")
    label: str
    reasoning_efforts: list[ReasoningEffort]
    vision: bool = Field(description="Whether the model can be shown images")


def _model(
    agent_provider: AgentProvider, id: str, label: str, efforts: tuple[ReasoningEffort, ...] | None = None
) -> IntelligenceModel:
    return IntelligenceModel(
        agent_provider=agent_provider,
        id=id,
        label=label,
        reasoning_efforts=list(efforts if efforts is not None else PROVIDER_REASONING_EFFORTS[agent_provider]),
        vision=True,
    )


# The models agentic capabilities support, in the order they are listed.
INTELLIGENCE_MODELS: tuple[IntelligenceModel, ...] = (
    _model("codex", "gpt-6.3-astra", "GPT-6.3 Astra"),
    _model("codex", "gpt-6.2-sol", "GPT-6.2 Sol", CODEX_EFFORTS_WITHOUT_PERSISTENT),
    _model("codex", "gpt-6.2-astra", "GPT-6.2 Astra", CODEX_EFFORTS_WITHOUT_PERSISTENT),
    _model("codex", "gpt-6.1-sol", "GPT-6.1 Sol", CODEX_EFFORTS_WITHOUT_PERSISTENT),
    _model("codex", "gpt-6.1-terra", "GPT-6.1 Terra", CODEX_EFFORTS_WITHOUT_PERSISTENT),
    _model("codex", "gpt-6-astra", "GPT-6 Astra", CODEX_EFFORTS_WITHOUT_PERSISTENT),
    _model("claude", "claude-opus-5-6", "Claude Opus 5.6"),
    _model("claude", "claude-opus-5-5", "Claude Opus 5.5"),
    _model("claude", "claude-sonnet-5-6", "Claude Sonnet 5.6"),
    _model("claude", "claude-sonnet-5-5", "Claude Sonnet 5.5"),
    _model("claude", "claude-fable-5-2", "Claude Fable 5.2"),
)


class IntelligenceChoice(BaseModel):
    """What runs an agentic capability: the agent provider, the AI model, and the reasoning effort."""

    agent_provider: AgentProvider
    model: str
    reasoning_effort: ReasoningEffort


class IntelligenceModels(BaseModel):
    """The AI models to pick from for agentic capabilities."""

    models: list[IntelligenceModel] = Field(description="Those of the agent providers that are installed")
    default: IntelligenceChoice = Field(
        description="What an agentic capability runs with when given no agent provider, model, or reasoning effort"
    )
