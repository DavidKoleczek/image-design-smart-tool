"""What generating with an image model through ElevenLabs takes, and whether an agent provider is installed to carry it."""

from image_design.capabilities.elevenlabs_image import generate
from image_design.intelligence.interface import resolve_agent_provider
from image_design.schemas import (
    DEFAULT_ELEVENLABS_IMAGE_MODEL,
    ELEVENLABS_IMAGE_MODELS,
    ElevenLabsImageMethod,
    ImageDesignError,
)


def describe() -> ElevenLabsImageMethod:
    try:
        resolve_agent_provider()
        problem = None
    except ImageDesignError as error:
        problem = str(error)
    return ElevenLabsImageMethod(
        ready=problem is None,
        problem=problem,
        formats=list(dict.fromkeys(each for model in ELEVENLABS_IMAGE_MODELS for each in model.formats)),
        models=list(ELEVENLABS_IMAGE_MODELS),
        default_model=DEFAULT_ELEVENLABS_IMAGE_MODEL,
        frame_ms=generate.FRAME_MS,
    )
