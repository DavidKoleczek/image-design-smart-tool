"""Shared fake AgentRun scaffolding reused by design, SVG drawing, and ChatGPT image tests."""

import asyncio
from collections.abc import AsyncIterator, Callable, Coroutine
from pathlib import Path
from typing import Any, Self
import uuid

from image_design.intelligence.events import EventLog
from image_design.intelligence.schemas import AgentEvent, AgentEventKind, AgentRequest, AgentResult
from image_design.schemas import ImageDesignError


class BaseFakeAgentRun:
    """In-process fake AgentRun backed by an EventLog, a steering queue, and an async behavior coroutine."""

    def __init__(self, request: AgentRequest, behavior: Callable[[Self], Coroutine[Any, Any, None]]) -> None:
        self.request = request
        self.cancels = 0
        self.steered: list[tuple[str, list[Path]]] = []
        self._session = request.resume or f"session-{uuid.uuid4().hex[:6]}"
        self._messages: asyncio.Queue[str] = asyncio.Queue()
        self._log = EventLog()
        self._ended: asyncio.Future[AgentResult] = asyncio.get_running_loop().create_future()
        self._task = asyncio.create_task(behavior(self))
        self._task.add_done_callback(self._raised)

    def _raised(self, task: asyncio.Task[None]) -> None:
        if not task.cancelled() and (error := task.exception()) is not None:
            self.end(AgentResult(error=f"The fake agent raised {error!r}", session_id=self._session))

    @property
    def session_id(self) -> str | None:
        return self._session

    def events(self) -> AsyncIterator[AgentEvent]:
        return self._log.replay()

    async def steer(self, message: str, images: list[Path] | None = None) -> None:
        if self._ended.done():
            raise ImageDesignError("The agent run has ended, so the steering message was not delivered.")
        self.steered.append((message, list(images or [])))
        self._messages.put_nowait(message)

    async def cancel(self) -> None:
        self.cancels += 1
        self._task.cancel()
        await asyncio.wait([self._task])
        self.end(AgentResult(cancelled=True, session_id=self._session))

    async def result(self) -> AgentResult:
        return await self._ended

    def emit(self, kind: AgentEventKind, text: str = "", **data: Any) -> None:
        self._log.emit(AgentEvent(kind=kind, text=text, data=data))

    def end(self, result: AgentResult) -> None:
        if not self._ended.done():
            self._ended.set_result(result)
            self._log.emit(AgentEvent(kind="terminal", text=result.error or result.text, data=result.model_dump()))

    async def message(self) -> str:
        return await self._messages.get()
