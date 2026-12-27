"""Image calls an image's agent makes: which agent's run made each, so the agent's conversation has them."""

import os
from pathlib import Path
from typing import NamedTuple

from image_design.schemas import ImageDesignError, ImageModelChoice, ImageProvider, ImageRunRecord
from image_design.shared.images.store import StoredImage, find_design, image_by_id

# Names the agent's run to the processes it starts, so each call made from them is that run's, whatever surface made
# it: the CLI, or a script of the agent's that calls the library.
PARENT = "IMAGE_DESIGN_PARENT"


class Parent(NamedTuple):
    """The agent's run a call names as its parent, and the image that run is kept with."""

    image: StoredImage
    run: ImageRunRecord


def parent_of(root: Path, data: Path, parent: str | None, name: str) -> Parent | None:
    """The agent's run that makes a call: the one named, else the one this process was started by, else None."""
    parent = parent or os.environ.get(PARENT) or None
    if parent is None:
        return None
    found = find_design(root, data, parent)
    if found is None:
        raise ImageDesignError(
            f"There is no agent's run {parent!r} in {data}, so this call on {name} can't be linked to it. An agent's "
            "calls show in its conversation only when they are on images in the same directory as its run. Make the "
            "call on the agent's own image or on another image in that directory, not on a copy somewhere else. If "
            f"the image really has to be somewhere else, unset {PARENT}: the call then runs on its own and won't show "
            "in the agent's conversation.",
            "no-such-run",
            name,
        )
    return Parent(*found)


def given(parent: Parent | None) -> ImageModelChoice | None:
    """What the agent's run that makes a call was given to make its images with; None for a call made on its own."""
    if parent is None:
        return None
    request = parent.run.request
    provider, model = request.get("image_provider"), request.get("image_model")
    if provider is not None:
        return ImageModelChoice(provider=provider, model=model)
    # A run kept before the provider was picked on its own.
    return ImageModelChoice.model_validate(model) if isinstance(model, str) else None


def given_model(parent: Parent | None, provider: ImageProvider) -> str | None:
    """The image model an agent's call to `provider` goes to when it names none: the one the agent was given there."""
    picked = given(parent)
    return picked.model if picked is not None and picked.provider == provider else None


def require_given(parent: Parent | None, choice: ImageModelChoice, name: str) -> None:
    """Raise for a call to another image model or provider than its agent was given, before anything is sent."""
    picked = given(parent)
    if picked is None or picked == choice:
        return
    use = f"generate-{picked.provider}-image" + (f" with --model {picked.model}" if picked.model else "")
    raise ImageDesignError(
        f"This agent was given {picked} to make its images with, not {choice}. Make the call with {use}.",
        "invalid-request",
        name,
    )


def record(run: ImageRunRecord, parent: Parent | None, image: StoredImage) -> None:
    """Note on the run the agent's run that made it, and link it to that agent's image when that is another one, so
    the agent's conversation has it."""
    if parent is None:
        return
    run.parent, run.parent_image = parent.run.id, parent.image.record.id
    if run.parent_image == image.record.id:
        return
    keeper = image_by_id(image.root, image.data, run.parent_image)
    if keeper is not None:
        keeper.link(image.record.id, run.id)
