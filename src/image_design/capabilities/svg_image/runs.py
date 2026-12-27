"""A drawing's run: an image run that also has the agent's session, and takes steering messages."""

from pathlib import Path
from typing import Protocol

from image_design.capabilities.svg_image import steering
from image_design.schemas import ImageDesignError, Mark
from image_design.shared.images.requests import Reference
from image_design.shared.images.steering import SteerableDetachedRun, SteerableInProcessRun, SteerableRun


class SvgRun(SteerableRun, Protocol):
    """An SVG being drawn: an image run, the agent's session, and a way to steer the agent."""


class SvgInProcessRun(SteerableInProcessRun):
    """A drawing whose agent this process runs."""

    def _prepare_steering(self, message: str, paths: list[Path], marks: list[Mark]) -> list[Reference]:
        return steering.prepared(message, paths, marks, self.name)

    def _ended_error(self) -> ImageDesignError:
        return _ended(self.name)


class SvgDetachedRun(SteerableDetachedRun):
    """A drawing whose agent a process of its own runs."""

    def _prepare_steering(self, message: str, paths: list[Path], marks: list[Mark]) -> list[Reference]:
        return steering.prepared(message, paths, marks, self.name)

    def _ended_error(self) -> ImageDesignError:
        return _ended(self.name)


def _ended(name: str) -> ImageDesignError:
    return ImageDesignError(
        f"The drawing of {name} has ended, so the message was not delivered. Start a new run with resume_session=True "
        "and the message as its prompt.",
        "not-running",
        name,
    )
