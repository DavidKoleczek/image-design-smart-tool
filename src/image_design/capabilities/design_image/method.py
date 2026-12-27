"""What the image's agent takes, and whether it can run: an agent provider installed to run it, and an image provider set
up to make the images it calls for."""

from pathlib import PurePosixPath

from image_design.intelligence.interface import installed, resolve_agent_provider
from image_design.schemas import (
    AGENT_PROVIDERS,
    DEFAULT_INTELLIGENCE_MODELS,
    DEFAULT_REASONING_EFFORT,
    IMAGE_FORMATS,
    INTELLIGENCE_MODELS,
    DesignImageMethod,
    ImageDesignError,
    ImageMethodSetup,
    ImageModelChoice,
    ImageProvider,
    IntelligenceChoice,
)
from image_design.shared.images import image_models
from image_design.shared.images.requests import invalid

ImageProviderSetups = dict[ImageProvider, ImageMethodSetup]


def describe(providers: ImageProviderSetups, preferred: list[ImageModelChoice]) -> DesignImageMethod:
    """The agent's method, with `preferred`, the config's image models, put first among those it can be given."""
    # Without one installed, the default names the first, which is the one a request would ask to be installed.
    provider = AGENT_PROVIDERS[0]
    try:
        provider = resolve_agent_provider()
        problem = None
    except ImageDesignError as error:
        problem = str(error)
    if problem is None and not any(setup.ready for setup in providers.values()):
        problem = "The agent makes its images at an image provider, and none is set up. " + " ".join(
            setup.problem for setup in providers.values() if setup.problem
        )
    order = ordered(preferred)
    return DesignImageMethod(
        ready=problem is None,
        problem=problem,
        formats=list(IMAGE_FORMATS),
        models=[model for model in INTELLIGENCE_MODELS if installed(model.agent_provider)],
        default=IntelligenceChoice(
            agent_provider=provider,
            model=DEFAULT_INTELLIGENCE_MODELS[provider],
            reasoning_effort=DEFAULT_REASONING_EFFORT,
        ),
        image_models=order,
        default_image_model=_first(order, None, providers),
    )


def ordered(preferred: list[ImageModelChoice]) -> list[ImageModelChoice]:
    """Every image model the agent can be given, in the order one is picked when none is: those of `preferred` it can
    be given, then the rest in the tool's own order."""
    offered = image_models.offered()
    # A model named in the config that the tool no longer offers is passed over, so an upgrade does not break it.
    return list(dict.fromkeys([*(choice for choice in preferred if choice in offered), *offered]))


def image_model(
    provider: ImageProvider | None,
    model: str | None,
    name: str,
    providers: ImageProviderSetups,
    preferred: list[ImageModelChoice],
) -> ImageModelChoice:
    """What the agent makes the image named `name` with: of the image models that are `model`, at `provider`, where
    those are named, the first in the order `preferred` sets whose provider is set up and that makes that image. Raises
    when there is none the agent can be given, its provider is not set up, or it cannot make that image."""
    wanted = [
        choice for choice in ordered(preferred) if provider in (None, choice.provider) and model in (None, choice.model)
    ]
    if not wanted:
        raise invalid(_unknown(provider, model), name)
    picked = _first(wanted, name, providers)
    setup, command = providers[picked.provider], image_models.command(picked.provider)
    if not setup.ready:
        raise ImageDesignError(
            f"The agent would make its images with {picked} through {command}, which is not set up. {setup.problem}",
            "not-set-up",
            name,
        )
    suffix, formats = _suffix(name), image_models.formats(picked)
    # Any other name is left to design_image, which says what it takes.
    if suffix in IMAGE_FORMATS and suffix not in formats:
        raise invalid(
            f"{picked} makes only {', '.join(formats)} images, so it cannot make {name}. Name one of those, or give "
            "the agent another image model.",
            name,
        )
    return picked


def _unknown(provider: ImageProvider | None, model: str | None) -> str:
    if provider == "chatgpt":
        return "ChatGPT chooses its own image model, so an image model cannot be picked with it. Leave it out."
    names = dict.fromkeys(
        choice.model for choice in image_models.offered() if choice.model and provider in (None, choice.provider)
    )
    where = f"{provider} has" if provider else "the agent can be given"
    return f"{model!r} is not an image model {where}. Pass one of: {', '.join(names)}."


def _first(order: list[ImageModelChoice], name: str | None, providers: ImageProviderSetups) -> ImageModelChoice:
    """The first of `order` whose provider is set up and that makes the image named `name`, any image when it is None.
    Else the first set up, or the first of all, so the request then says why it cannot be made."""
    suffix = _suffix(name) if name is not None else None
    ready = [choice for choice in order if providers[choice.provider].ready]
    makes = [choice for choice in ready if suffix not in IMAGE_FORMATS or suffix in image_models.formats(choice)]
    return (makes or ready or order)[0]


def _suffix(name: str) -> str:
    return PurePosixPath(name.replace("\\", "/")).suffix.lower()
