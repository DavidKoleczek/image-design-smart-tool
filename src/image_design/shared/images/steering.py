"""Steering an agent's run while it works, from any process: each message is a folder in its run's folder.

The process running the agent looks for new ones as it looks for a cancel, delivers each to the agent, and moves it to
the run's delivered messages.
"""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
import secrets
from typing import Protocol

from pydantic import BaseModel, Field

from image_design.intelligence.interface import AgentRun
from image_design.intelligence.schemas import Steering as SteeringMode
from image_design.schemas import ImageDesignError, Mark
from image_design.shared.images import marks as marking
from image_design.shared.images import requests
from image_design.shared.images import runs as image_runs
from image_design.shared.images.requests import Reference, invalid, write_references
from image_design.shared.images.runs import DetachedRun, ImageRun, InProcessRun, RunOutput

STEER = "steer"
STEERED = "steered"
MESSAGE = "steering.json"


class Steering(BaseModel):
    """One message for the agent, as its folder keeps it."""

    message: str
    origin: str | None = None
    references: list[str] = Field(default_factory=list, description="Files in the message's folder")
    marks: list[Mark] = Field(default_factory=list)


PrepareSteering = Callable[[Steering, Path, list[Path]], Awaitable[tuple[str, list[Path]]]]


class SteerableRun(ImageRun, Protocol):
    """An agent's run on an image: an image run, the agent's session, and a way to steer the agent."""

    @property
    def session_id(self) -> str | None:
        """The agent's session, which a later run can resume; None until the agent provider has made it."""
        ...

    async def steer(
        self,
        message: str,
        origin: str | None = None,
        references: list[Path] | None = None,
        marks: list[Mark] | None = None,
    ) -> None:
        """Send the agent a message while it works, with images to show it and marks on the image."""
        ...


class SteerableInProcessRun(InProcessRun):
    """An agent's run this process runs, which keeps a session and takes steering messages."""

    @property
    def session_id(self) -> str | None:
        return self._run.session_id

    def _prepare_steering(self, message: str, paths: list[Path], marks: list[Mark]) -> list[Reference]:
        return prepare_steering(message, paths, marks, self.name, "Say what the agent should do.")

    def _ended_error(self) -> ImageDesignError:
        return ImageDesignError(
            f"The run on {self.name} has ended, so the message was not delivered. Start a new run with "
            "resume_session=True and the message as its prompt.",
            "not-running",
            self.name,
        )

    async def steer(
        self,
        message: str,
        origin: str | None = None,
        references: list[Path] | None = None,
        marks: list[Mark] | None = None,
    ) -> None:
        if self._task.done():
            raise self._ended_error()
        sent = await asyncio.to_thread(self._prepare_steering, message, references or [], marks or [])
        send(self._folder, message, origin, sent, marks or [])


class SteerableDetachedRun(DetachedRun):
    """An agent's run a process of its own runs, which keeps a session and takes steering messages."""

    @property
    def session_id(self) -> str | None:
        return self._record().session_id

    def _prepare_steering(self, message: str, paths: list[Path], marks: list[Mark]) -> list[Reference]:
        return prepare_steering(message, paths, marks, self.name, "Say what the agent should do.")

    def _ended_error(self) -> ImageDesignError:
        return ImageDesignError(
            f"The run on {self.name} has ended, so the message was not delivered. Start a new run with "
            "resume_session=True and the message as its prompt.",
            "not-running",
            self.name,
        )

    async def steer(
        self,
        message: str,
        origin: str | None = None,
        references: list[Path] | None = None,
        marks: list[Mark] | None = None,
    ) -> None:
        if not await asyncio.to_thread(self._running):
            raise self._ended_error()
        sent = await asyncio.to_thread(self._prepare_steering, message, references or [], marks or [])
        send(self._run_folder, message, origin, sent, marks or [])


def prepare_steering(message: str, paths: list[Path], marks: list[Mark], name: str, empty_hint: str) -> list[Reference]:
    """Validate a steering message and its marks, and convert its references for showing."""
    if not message.strip():
        raise invalid(f"The message is empty. {empty_hint}", name)
    marking.require_marks(marks)
    return requests.references(paths)


def send(run_folder: Path, message: str, origin: str | None, sent: list[Reference], marks: list[Mark]) -> None:
    """Leave the message in the run's folder, written aside and renamed so the run never reads half of one."""
    folder = run_folder / STEER
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{datetime.now(UTC):%Y%m%d-%H%M%S-%f}-{secrets.token_hex(3)}"
    partial = folder / f".{name}.tmp"
    partial.mkdir()
    files = write_references(sent, partial)
    steering = Steering(message=message, origin=origin, references=[file.name for file in files], marks=marks)
    (partial / MESSAGE).write_text(steering.model_dump_json(indent=2), encoding="utf-8")
    partial.rename(folder / name)


def pending(run_folder: Path) -> list[Path]:
    """The folders of the messages not yet delivered, oldest first."""
    folder = run_folder / STEER
    if not folder.is_dir():
        return []
    return sorted(path for path in folder.iterdir() if path.is_dir() and not path.name.startswith("."))


def read(message: Path) -> Steering:
    return Steering.model_validate_json((message / MESSAGE).read_text(encoding="utf-8"))


def delivered(message: Path, run_folder: Path) -> Path:
    """Move a delivered message to the run's delivered messages, where its files stay for the agent, and return it."""
    target = run_folder / STEERED / message.name
    target.parent.mkdir(parents=True, exist_ok=True)
    message.rename(target)
    return target


async def deliver_steering(
    agent: AgentRun,
    steering_mode: SteeringMode,
    run_folder: Path,
    output: RunOutput,
    prepare: PrepareSteering,
) -> None:
    """Deliver each steering message left for the run, looking for them as often as for a cancel."""
    while True:
        for message in pending(run_folder):
            await _deliver_one(agent, steering_mode, message, run_folder, output, prepare)
        await asyncio.sleep(image_runs.POLL_SECONDS)


async def _deliver_one(
    agent: AgentRun,
    steering_mode: SteeringMode,
    message: Path,
    run_folder: Path,
    output: RunOutput,
    prepare: PrepareSteering,
) -> None:
    given = read(message)
    folder = delivered(message, run_folder)
    attached = [folder / name for name in given.references]
    text, shown = await prepare(given, folder, attached)
    error: str | None = None
    try:
        await agent.steer(text, shown)
    except ImageDesignError as failure:
        error = str(failure)
    output.event(
        "steered",
        f"Steered: {given.message}" if error is None else f"The steering message was not delivered: {error}",
        {
            "message": given.message,
            "origin": given.origin,
            "references": [str(path) for path in attached],
            "marks": [mark.model_dump(mode="json") for mark in given.marks],
            "steering": steering_mode,
            "error": error,
        },
    )
