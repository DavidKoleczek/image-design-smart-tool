"""Schemas for OpenAI, ChatGPT, ElevenLabs image models, methods, provider statuses, and tool config."""

from typing import Literal

from pydantic import BaseModel, Field

from image_design.schema_models.core import AgentProvider, IntelligenceChoice, IntelligenceModel, ReasoningEffort
from image_design.schema_models.images import ImageModelChoice, ImageProvider

OpenAIImageQuality = Literal["low", "medium", "high", "xhigh", "max", "auto"]
OpenAIImageComplexity = Literal["low", "medium", "high"]
OpenAIImageBackground = Literal["transparent", "opaque", "auto"]
ImageSetting = Literal["aspect_ratio", "resolution", "quality", "complexity", "background", "thinking_level"]


class OpenAIImageModel(BaseModel):
    """An OpenAI image model the tool supports, and its prices in US dollars per million tokens."""

    id: str
    label: str
    pricing: str = Field(description="The page the prices are from")
    text_input: float
    image_input: float
    image_output: float


OPENAI_IMAGE_MODELS: tuple[OpenAIImageModel, ...] = (
    OpenAIImageModel(
        id="gpt-image-2.6-sunburst",
        label="GPT Image 2.6 Sunburst",
        pricing="https://developers.openai.com/api/docs/models/gpt-image-2.6-sunburst",
        text_input=5.0,
        image_input=8.0,
        image_output=30.0,
    ),
    OpenAIImageModel(
        id="gpt-image-2.6-flare",
        label="GPT Image 2.6 Flare",
        pricing="https://developers.openai.com/api/docs/models/gpt-image-2.6-flare",
        text_input=5.0,
        image_input=8.0,
        image_output=30.0,
    ),
)
DEFAULT_OPENAI_IMAGE_MODEL = "gpt-image-2.6-sunburst"
# The agent only hands the request to the image tool, which needs little reasoning.
DEFAULT_CHATGPT_REASONING_EFFORT: ReasoningEffort = "medium"


class ElevenLabsImageModel(BaseModel):
    """An image model the tool offers through ElevenLabs, and what a call to it takes."""

    id: str = Field(description="ElevenLabs's ID for it")
    label: str
    settings: dict[ImageSetting, list[str]] = Field(
        description="The settings it takes, each with its values. It takes no other setting"
    )
    custom_size: bool = Field(
        default=False,
        description="Whether it takes an exact width and height in place of an aspect ratio and resolution",
    )
    formats: list[str] = Field(default=[".png"], description="The extensions the name of an image it makes can end in")
    frames: list[int] = Field(
        default_factory=list, description="How many frames a .gif can have; empty when it makes none"
    )
    max_images: int = Field(
        description="The images a request can send, counting the image being edited and its marked copy"
    )


GPT_IMAGE_SETTINGS: dict[ImageSetting, list[str]] = {
    "aspect_ratio": [
        "auto",
        "1:1",
        "4:5",
        "5:4",
        "3:4",
        "4:3",
        "2:3",
        "3:2",
        "1:2",
        "2:1",
        "9:16",
        "16:9",
        "21:9",
        "1:3",
        "3:1",
    ],
    "resolution": ["1K", "2K", "4K"],
    "quality": ["low", "medium", "high", "xhigh", "max"],
    "background": ["transparent", "opaque", "auto"],
}
GPT_IMAGE_FRAMES = [2, 3, 4, 5, 6, 8, 9, 12, 16]
ELEVENLABS_IMAGE_MODELS: tuple[ElevenLabsImageModel, ...] = (
    ElevenLabsImageModel(
        id="gpt-image-2.6-sunburst",
        label="GPT Image 2.6 Sunburst",
        settings=GPT_IMAGE_SETTINGS,
        custom_size=True,
        formats=[".png", ".gif"],
        frames=GPT_IMAGE_FRAMES,
        max_images=10,
    ),
    ElevenLabsImageModel(
        id="gpt-image-2.6-flare",
        label="GPT Image 2.6 Flare",
        settings=GPT_IMAGE_SETTINGS,
        custom_size=True,
        formats=[".png", ".gif"],
        frames=GPT_IMAGE_FRAMES,
        max_images=10,
    ),
    ElevenLabsImageModel(
        id="gemini-nano-banana-3",
        label="Nano Banana 3",
        settings={
            "aspect_ratio": [
                "auto",
                "1:1",
                "2:3",
                "3:2",
                "3:4",
                "4:3",
                "4:5",
                "5:4",
                "9:16",
                "16:9",
                "21:9",
                "1:4",
                "4:1",
                "1:8",
                "8:1",
            ],
            "resolution": ["1K", "2K", "4K", "8K"],
            "background": ["transparent", "opaque", "auto"],
            "thinking_level": ["minimal", "medium", "high"],
        },
        max_images=14,
    ),
    ElevenLabsImageModel(
        id="muse-image-2",
        label="Muse Image 2",
        settings={
            "aspect_ratio": ["auto", "21:9", "16:9", "3:2", "4:3", "5:4", "1:1", "4:5", "3:4", "2:3", "9:16"],
        },
        max_images=10,
    ),
)
DEFAULT_ELEVENLABS_IMAGE_MODEL = "gpt-image-2.6-sunburst"


class OpenAIKeyStatus(BaseModel):
    """Where the OpenAI API key comes from. The key itself is never part of it."""

    source: Literal["environment", "saved"] | None = Field(
        description="What requests are sent with: the OPENAI_API_KEY environment variable, which wins, or the key "
        "saved in the platform's credential store; None when there is no key"
    )
    saved: bool = Field(description="Whether a key is saved, also when the environment's is the one used")


class ImageMethodSetup(BaseModel):
    """Whether a way of making images can run on this machine, and the names it makes."""

    ready: bool = Field(
        description="Whether what it needs is installed and configured; a sign-in is checked when a request is sent"
    )
    problem: str | None = Field(description="What to set up, when it is not ready")
    formats: list[str] = Field(description="The extensions the name of an image it makes can end in")


class OpenAIImageSizes(BaseModel):
    """The sizes a still image can have. An animation only needs each side to be a multiple of `step`."""

    step: int = Field(description="Each side is a multiple of this")
    max_edge: int
    max_ratio: float = Field(description="The most the long side can be of the short side")
    min_pixels: int
    max_pixels: int


class OpenAIImageMethod(ImageMethodSetup):
    """What `generate_openai_image` takes."""

    models: list[OpenAIImageModel]
    default_model: str
    sizes: OpenAIImageSizes
    qualities: list[OpenAIImageQuality]
    complexities: list[OpenAIImageComplexity]
    backgrounds: list[OpenAIImageBackground]
    max_images: int = Field(description="The images a request can send, counting the image being edited")
    max_previews: int
    frames: tuple[int, int] = Field(description="The fewest and the most frames an animation can have")
    frame_ms: tuple[int, int] = Field(description="The shortest and the longest a frame can last")


class ChatGPTImageMethod(ImageMethodSetup):
    """What `generate_chatgpt_image` takes."""

    models: list[IntelligenceModel] = Field(description="The Codex models that can carry the request")
    default_model: str
    default_reasoning_effort: ReasoningEffort
    max_images: int = Field(description="The images a request can send, counting the image being edited")


class ElevenLabsImageMethod(ImageMethodSetup):
    """What `generate_elevenlabs_image` takes. Each model has its own settings and formats."""

    models: list[ElevenLabsImageModel]
    default_model: str
    frame_ms: tuple[int, int] = Field(description="The shortest and the longest a frame of a .gif can last")


class SvgImageMethod(ImageMethodSetup):
    """What `draw_svg_image` takes."""

    models: list[IntelligenceModel] = Field(description="Those of the agent providers that are installed")
    default: IntelligenceChoice
    default_canvas: tuple[int, int]
    export_formats: list[str] = Field(description="The extensions `export_svg_image` renders to")


class DesignImageMethod(ImageMethodSetup):
    """What `design_image` takes: the agent that writes the image calls, and the image model it makes them with."""

    models: list[IntelligenceModel] = Field(description="Those of the agent providers that are installed")
    default: IntelligenceChoice
    image_models: list[ImageModelChoice] = Field(
        description="Every image model the agent can be given, in the order one is picked when none is: the config's "
        "`design_image_models`, then the rest in the tool's own order"
    )
    default_image_model: ImageModelChoice = Field(
        description="What the agent makes its images with when none is picked: the first of `image_models` whose "
        "method is set up, or the first when none is. For an image whose format that one cannot make, the first that "
        "can is picked"
    )


class ImageMethods(BaseModel):
    """The ways of making an image, and the agent that directs the image providers'."""

    openai: OpenAIImageMethod
    chatgpt: ChatGPTImageMethod
    elevenlabs: ElevenLabsImageMethod
    svg: SvgImageMethod
    design: DesignImageMethod

    def describe(self) -> str:
        openai, chatgpt, elevenlabs, svg, design = self.openai, self.chatgpt, self.elevenlabs, self.svg, self.design
        sizes = openai.sizes
        size_limits = (
            f"each side a multiple of {sizes.step}, at most {sizes.max_edge}; {sizes.min_pixels:,} to "
            f"{sizes.max_pixels:,} pixels; the long side at most {sizes.max_ratio:g} times the short side"
        )
        limits = f"{openai.max_images} images sent and {openai.max_previews} previews"
        (fewest, most), (shortest, longest) = openai.frames, openai.frame_ms
        agent, designer = (
            f"--agent-provider {choice.agent_provider} --model {choice.model} "
            f"--reasoning-effort {choice.reasoning_effort}"
            for choice in (svg.default, design.default)
        )
        width, height = svg.default_canvas
        blocks = [
            _method_lines(
                "generate-openai-image",
                openai,
                [
                    "Models: " + _with_default([model.id for model in openai.models], openai.default_model),
                    f"Sizes: {size_limits}",
                    "Qualities: " + ", ".join(openai.qualities),
                    "Complexities: " + ", ".join(openai.complexities),
                    "Backgrounds: " + ", ".join(openai.backgrounds),
                    f"At most {limits}",
                    f"A .gif: {fewest} to {most} frames of {shortest} to {longest} ms",
                ],
            ),
            _method_lines(
                "generate-chatgpt-image",
                chatgpt,
                [
                    "Codex models: " + _with_default([model.id for model in chatgpt.models], chatgpt.default_model),
                    f"Reasoning effort: {chatgpt.default_reasoning_effort} by default",
                    f"At most {chatgpt.max_images} images sent",
                ],
            ),
            _method_lines(
                "generate-elevenlabs-image",
                elevenlabs,
                [_elevenlabs_model(model, elevenlabs) for model in elevenlabs.models],
            ),
            _method_lines(
                "draw-svg-image",
                svg,
                [
                    f"Agent: {agent} by default; `image-design list-intelligence-models` lists the others",
                    f"Canvas: {width}x{height} by default",
                    "Exports to: " + ", ".join(svg.export_formats),
                ],
            ),
            _method_lines(
                "design-image",
                design,
                [
                    f"Agent: {designer} by default; `image-design list-intelligence-models` lists the others",
                    f"Image model: {_choice_flags(design.default_image_model)} by default",
                    (
                        "Image models, the first set up picked when none is: "
                        + ", ".join(str(choice) for choice in design.image_models)
                        + "; `image-design config` changes the order"
                    ),
                ],
            ),
        ]
        return "\n\n".join(blocks)


def _method_lines(command: str, method: ImageMethodSetup, facts: list[str]) -> str:
    ready = "ready" if method.ready else f"not set up. {method.problem}"
    lines = [f"{command}: {ready}", f"- Names end in: {', '.join(method.formats)}"]
    lines.extend(f"- {fact}" for fact in facts)
    return "\n".join(lines)


def _elevenlabs_model(model: ElevenLabsImageModel, method: ElevenLabsImageMethod) -> str:
    named = f"{model.id} (default)" if model.id == method.default_model else model.id
    takes = [f"{name} {', '.join(values)}" for name, values in model.settings.items()]
    if model.custom_size:
        takes.append("or an exact size")
    takes.append(f"at most {model.max_images} images sent")
    if model.frames:
        shortest, longest = method.frame_ms
        frames = ", ".join(str(count) for count in model.frames)
        takes.append(f"a .gif of {frames} frames of {shortest} to {longest} ms")
    return f"{named}: {'; '.join(takes)}"


def _choice_flags(choice: ImageModelChoice) -> str:
    model = f" --image-model {choice.model}" if choice.model else ""
    return f"--image-provider {choice.provider}{model}"


def _with_default(values: list[str], default: str) -> str:
    return ", ".join(f"{value} (default)" if value == default else value for value in values) or "none installed"


class AgentProviderStatus(BaseModel):
    """One agent provider on this machine: whether it is installed, and whether and how it is signed in."""

    agent_provider: AgentProvider
    installed: bool = Field(description="Whether the tool was installed with it, and so with its runtime")
    signed_in: bool = Field(description="Whether its runtime has credentials to run with")
    signed_in_with: str | None = Field(
        description="How, in the runtime's own words, such as its subscription, an API key, or a cloud provider; None "
        "when not signed in"
    )
    problem: str | None = Field(description="What keeps it from running and how to fix that; None when it can run")


class AgentProviders(BaseModel):
    """Every agent provider the agentic capabilities can run through, in `AGENT_PROVIDERS` order."""

    agent_providers: list[AgentProviderStatus]

    def describe(self) -> str:
        lines = []
        for status in self.agent_providers:
            if status.signed_in:
                lines.append(f"- {status.agent_provider}: signed in with {status.signed_in_with}")
            else:
                standing = "installed, not signed in" if status.installed else "not installed"
                lines.append(f"- {status.agent_provider}: {standing}. {status.problem}")
        return "\n".join(lines)


class ImageProviderSignIn(BaseModel):
    """Whether an agent provider on this machine is signed in to an image provider."""

    agent_provider: AgentProvider
    signed_in: bool
    sign_in: str = Field(description="The command that signs it in, which a person runs once in a terminal")
    problem: str | None = Field(description="Why it could not be asked; None when it could")


class ImageProviderStatus(BaseModel):
    """One image provider: whether a request to it can be sent from this machine."""

    image_provider: ImageProvider
    ready: bool
    problem: str | None = Field(description="What to set up; None when it is ready")
    sign_ins: list[ImageProviderSignIn] = Field(
        default_factory=list,
        description="For a provider reached through an agent provider's sign-in, each agent provider's. One is enough",
    )


class ImageProviders(BaseModel):
    """Every image provider, in `IMAGE_PROVIDERS` order."""

    image_providers: list[ImageProviderStatus]

    def describe(self) -> str:
        lines = []
        for status in self.image_providers:
            lines.append(f"- {status.image_provider}: {'ready' if status.ready else f'not set up. {status.problem}'}")
            for sign_in in status.sign_ins:
                standing = (
                    "signed in" if sign_in.signed_in else sign_in.problem or f"not signed in. Run {sign_in.sign_in}"
                )
                lines.append(f"  - {sign_in.agent_provider}: {standing}")
        return "\n".join(lines)


class ImageDesignConfig(BaseModel):
    """config.json in the user's config directory: the person's defaults for the tool, the same in every directory."""

    design_image_models: list[ImageModelChoice] = Field(
        default_factory=list,
        description="The image models `design_image` picks from, in order, when it is given none, each at its image "
        "provider. The first whose provider is set up and that makes the image's format is picked. Those left out "
        "follow in the tool's own order, so an empty list is that order",
    )
