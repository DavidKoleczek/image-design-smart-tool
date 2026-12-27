"""A run of an image's agent: an image run kept in designs.json, which has the agent's session and takes steering."""

from pathlib import Path
from typing import Protocol

from image_design.capabilities.design_image import steering
from image_design.schemas import ImageDesignError, ImageRunRecord, Mark
from image_design.shared.images.requests import Reference
from image_design.shared.images.steering import SteerableDetachedRun, SteerableInProcessRun, SteerableRun
from image_design.shared.images.store import load_designs


class DesignRun(SteerableRun, Protocol):
    """An image's agent at work: an image run, the agent's session, and a way to steer the agent."""


class DesignInProcessRun(SteerableInProcessRun):
    """An image's agent this process runs. Its record is kept with the image's agent's runs."""

    needs_image = False

    def _save(self) -> None:
        self._image.save_designs()

    def _prepare_steering(self, message: str, paths: list[Path], marks: list[Mark]) -> list[Reference]:
        return steering.prepared(message, paths, marks, self.name)

    def _ended_error(self) -> ImageDesignError:
        return _ended(self.name)


class DesignDetachedRun(SteerableDetachedRun):
    """An image's agent a process of its own runs."""

    def _records(self) -> list[ImageRunRecord]:
        return load_designs(self.folder)

    def _prepare_steering(self, message: str, paths: list[Path], marks: list[Mark]) -> list[Reference]:
        return steering.prepared(message, paths, marks, self.name)

    def _ended_error(self) -> ImageDesignError:
        return _ended(self.name)


def _ended(name: str) -> ImageDesignError:
    return ImageDesignError(
        f"The agent working on {name} has ended, so the message was not delivered. Start a new run with "
        "resume_session=True and the message as its prompt.",
        "not-running",
        name,
    )
