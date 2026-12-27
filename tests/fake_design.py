"""An agent provider faked for `design_image`: an agent that makes image calls through the library, as the real one
makes them through the CLI, with the environment its run gives its processes."""

import asyncio
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any
import uuid

from fake_agent import BaseFakeAgentRun
import pytest

from image_design import lib
from image_design.capabilities.design_image import design
from image_design.capabilities.design_image.agent_setup import agent_request as tooling
from image_design.intelligence.schemas import AgentRequest, AgentResult, Steering
from image_design.schemas import ImageDesignError, ImageProvider, ImageResult
from image_design.shared.images import calls, runs


class FakeDesignRun(BaseFakeAgentRun):
    """An agent that works as its behavior says, and records what it was sent."""

    @property
    def parent(self) -> str:
        """The agent's run, as its processes are told it."""
        return self.request.environment[calls.PARENT]

    async def generates(
        self, prompt: str, name: str, provider: ImageProvider = "openai", **arguments: Any
    ) -> ImageResult:
        """Make an image call as the agent's shell would, and see what the command printed."""
        call_id = f"call-{uuid.uuid4().hex[:8]}"
        command = f"image-design generate-{provider}-image {prompt!r} --name {name}"
        self.emit(
            "tool_call", f"Bash {command}", tool_call_id=call_id, tool_name="Bash", arguments={"command": command}
        )
        try:
            generate = lib.generate_openai_image if provider == "openai" else lib.generate_elevenlabs_image
            made = await generate(prompt=prompt, name=name, parent=self.parent, **arguments)
            result = await made.result()
        except ImageDesignError as error:
            self.emit("tool_result", str(error), tool_call_id=call_id, tool_name="Bash", success=False)
            raise
        said = result.error or "\n".join(str(version.file) for version in result.versions) or result.status
        self.emit("tool_result", said, tool_call_id=call_id, tool_name="Bash", success=result.status == "done")
        return result

    def finishes(self, text: str = "I made the image.") -> None:
        self.emit("message", text)
        self.emit("usage", model="fake", input_tokens=200, output_tokens=40, cost={"USD": 0.02})
        self.end(AgentResult(text=text, session_id=self._session))


Behavior = Callable[[FakeDesignRun], Coroutine[Any, Any, None]]


def edits(name: str = "cactus.png", prompt: str = "Remove the flower bud from image 1.", **arguments: Any) -> Behavior:
    async def behave(run: FakeDesignRun) -> None:
        await run.generates(prompt, name, **arguments)
        run.finishes()

    return behave


def makes(*names: str) -> Behavior:
    async def behave(run: FakeDesignRun) -> None:
        for name in names:
            await run.generates(f"A variant for {name}.", name)
        run.finishes()

    return behave


def says(text: str) -> Behavior:
    async def behave(run: FakeDesignRun) -> None:
        run.finishes(text)

    return behave


async def says_where_it_runs(run: FakeDesignRun) -> None:
    assert run.request.workspace is not None
    run.finishes(str(run.request.workspace.path))


def waits_for_a_message() -> Behavior:
    async def behave(run: FakeDesignRun) -> None:
        heard = await run.message()
        run.finishes(f"Heard: {heard}")

    return behave


async def hangs(run: FakeDesignRun) -> None:
    await asyncio.Event().wait()


class FakeDesignAgent:
    """Stands in for an agent provider, recording each agent it starts."""

    implementation = "fake"
    steering: Steering = "queued"

    def __init__(self) -> None:
        self.behavior: Behavior = says("Nothing to do.")
        self.runs: list[FakeDesignRun] = []

    def preflight(self) -> None:
        pass

    async def start(self, request: AgentRequest) -> FakeDesignRun:
        run = FakeDesignRun(request, self.behavior)
        self.runs.append(run)
        return run


def fake_designer(monkeypatch: pytest.MonkeyPatch, state: Path) -> FakeDesignAgent:
    fake = FakeDesignAgent()
    monkeypatch.setattr(design, "resolve_agent_provider", lambda provider: provider or "claude")
    monkeypatch.setattr(
        design,
        "select_intelligence",
        lambda intelligence, provider, model, defaults: (intelligence or fake, model or "fake-model"),
    )
    monkeypatch.setattr(tooling, "state_directory", lambda: state)
    monkeypatch.setattr(runs, "POLL_SECONDS", 0.01)
    return fake
