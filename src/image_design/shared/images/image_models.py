"""The image models at every image provider, and what a call to each takes, for code that works with any of them."""

from typing import get_args

from image_design.schemas import (
    DEFAULT_ELEVENLABS_IMAGE_MODEL,
    DEFAULT_OPENAI_IMAGE_MODEL,
    ELEVENLABS_IMAGE_MODELS,
    IMAGE_FORMATS,
    IMAGE_PROVIDERS,
    OPENAI_IMAGE_MODELS,
    ElevenLabsImageModel,
    ImageModelChoice,
    ImageProvider,
    ImageSetting,
    OpenAIImageBackground,
    OpenAIImageComplexity,
    OpenAIImageQuality,
)
from image_design.shared.images.requests import invalid

CHATGPT = ImageModelChoice(provider="chatgpt")
CHATGPT_FORMATS = [".png"]


def command(provider: ImageProvider) -> str:
    """The tool's command that makes an image at the provider."""
    return f"generate-{provider}-image"


def models(provider: ImageProvider) -> list[ImageModelChoice]:
    """The image models the provider has, its default first."""
    match provider:
        case "openai":
            ids = [DEFAULT_OPENAI_IMAGE_MODEL, *(model.id for model in OPENAI_IMAGE_MODELS)]
        case "elevenlabs":
            ids = [DEFAULT_ELEVENLABS_IMAGE_MODEL, *(model.id for model in ELEVENLABS_IMAGE_MODELS)]
        case "chatgpt":
            return [CHATGPT]
    return [ImageModelChoice(provider=provider, model=model) for model in dict.fromkeys(ids)]


def offered() -> list[ImageModelChoice]:
    """Every image model at every provider, in the tool's own order."""
    return [choice for provider in IMAGE_PROVIDERS for choice in models(provider)]


def elevenlabs_model(model: str | None) -> ElevenLabsImageModel:
    """The model ElevenLabs has by that ID, its default when None."""
    wanted = model or DEFAULT_ELEVENLABS_IMAGE_MODEL
    for known in ELEVENLABS_IMAGE_MODELS:
        if known.id == wanted:
            return known
    names = ", ".join(known.id for known in ELEVENLABS_IMAGE_MODELS)
    raise invalid(f"{wanted!r} is not an image model the tool offers through ElevenLabs. Pass one of: {names}.", None)


def formats(choice: ImageModelChoice) -> list[str]:
    """The extensions the name of an image it makes can end in."""
    match choice.provider:
        case "openai":
            return list(IMAGE_FORMATS)
        case "chatgpt":
            return CHATGPT_FORMATS
        case "elevenlabs":
            return elevenlabs_model(choice.model).formats


def settings(choice: ImageModelChoice) -> dict[ImageSetting, list[str]]:
    """The settings an agent can be told to pass to its calls to it, each with its values."""
    match choice.provider:
        case "openai":
            return {
                "quality": list(get_args(OpenAIImageQuality)),
                "complexity": list(get_args(OpenAIImageComplexity)),
                "background": list(get_args(OpenAIImageBackground)),
            }
        case "chatgpt":
            return {"background": ["transparent"]}
        case "elevenlabs":
            return elevenlabs_model(choice.model).settings


def option(choice: ImageModelChoice, setting: ImageSetting, value: str) -> str:
    """What passes the setting on to the provider's command."""
    if choice.provider == "chatgpt":
        # The one setting it takes, which its command has a flag for.
        return "--transparent"
    return f"--{setting.replace('_', '-')} {value}"


def takes_size(choice: ImageModelChoice) -> bool:
    """Whether a call to it takes an exact width and height."""
    match choice.provider:
        case "openai":
            return True
        case "chatgpt":
            return False
        case "elevenlabs":
            return elevenlabs_model(choice.model).custom_size


def require_setting(choice: ImageModelChoice, setting: ImageSetting, value: str, name: str | None) -> None:
    """Raise for a setting it does not take, or a value the setting does not have."""
    values = settings(choice).get(setting)
    if values is None:
        takes = ", ".join(settings(choice)) or "none"
        raise invalid(f"{choice} does not take {setting}. Leave it out. The settings it takes: {takes}.", name)
    if value not in values:
        raise invalid(f"{choice} does not take {value!r} as its {setting}. Pass one of: {', '.join(values)}.", name)
