"""Everything the agent drawing an SVG is given: its prompt, work folder, session, and build follow-up hook, in the one
request either agent provider starts an agent from."""

import asyncio
from pathlib import Path

from image_design.capabilities.svg_image import build
from image_design.capabilities.svg_image.agent_setup import prompting
from image_design.intelligence.schemas import AgentRequest, HostWorkspace
from image_design.schemas import ImageDesignError, ReasoningEffort

# The run's own timeout stops the agent. The agent's is a backstop, so it never ends the run first.
AGENT_GRACE_SECONDS = 60


def agent_request(
    prompt: str,
    model: str,
    reasoning_effort: ReasoningEffort,
    images: list[Path],
    work: Path,
    session_directory: Path,
    timeout_seconds: int | None,
    resume: str | None,
) -> AgentRequest:
    """What the agent drawing an SVG is started with, in the session `resume` when it goes on in one."""
    return AgentRequest(
        prompt=prompt,
        model=model,
        images=images,
        workspace=HostWorkspace(path=work),
        writable=True,
        reasoning_effort=reasoning_effort,
        timeout_seconds=None if timeout_seconds is None else timeout_seconds + AGENT_GRACE_SECONDS,
        resume=resume,
        session_directory=session_directory,
        follow_up=Checking(work).follow_up,
    )


class Checking:
    """The build the agent is handed once, when it finishes a turn without having built image.py as it is."""

    def __init__(self, work: Path) -> None:
        self._work = work
        self._asked = False

    async def follow_up(self) -> str | None:
        if self._asked or await asyncio.to_thread(build.built, self._work):
            return None
        self._asked = True
        try:
            check = await asyncio.to_thread(build.build, self._work)
        except ImageDesignError as error:
            return prompting.checked(f"The build failed. {error}")
        return prompting.checked(check.describe())
