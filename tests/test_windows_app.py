"""End-to-end tests of the Windows tray app IPC bridge through AppServer MCP tools."""

from collections.abc import Iterator
import json
import os
import socket
import threading
from typing import Any

from mcp import Client
from mcp.types import TextContent
import pytest

from image_design import lib
from image_design.capabilities.app import windows_app

TOKEN = "0f1e2d3c4b5a"
STATE = {"version": "0.5.0", "update": None, "updating": False, "start_at_sign_in": False, "skill": None}
TOOLS = [
    "read_windows_app",
    "change_windows_app",
    "check_for_update",
    "install_update",
    "install_agent_provider",
    "list_skill_agents",
    "install_skill",
    "remove_skill",
]
ARGUMENTS: dict[str, dict[str, Any]] = {
    "install_agent_provider": {"agent_provider": "claude"},
    "install_skill": {"agents": [], "mode": "symlink"},
}
AGENTS = {
    "home": "C:\\Users\\me",
    "shared": "C:\\Users\\me\\.agents\\skills",
    "agents": [
        {"id": "codex", "name": "Codex", "folder": "C:\\Users\\me\\.agents\\skills", "shares": True, "detected": True},
        {
            "id": "claude-code",
            "name": "Claude Code",
            "folder": "C:\\Users\\me\\.claude\\skills",
            "shares": False,
            "detected": True,
        },
    ],
    "installed": ["codex"],
}


class StandIn:
    """Listens as the Windows app does, keeps what it was asked, and answers with `answer`."""

    def __init__(self) -> None:
        self.asked: list[dict[str, Any]] = []
        self.answer: Any = {"ok": True, "state": STATE}
        self._listener = socket.create_server(("127.0.0.1", 0))
        self.port = int(self._listener.getsockname()[1])
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        while True:
            try:
                connection, _ = self._listener.accept()
            except OSError:
                return
            with connection, connection.makefile("rwb") as lines:
                self.asked.append(json.loads(lines.readline()))
                answer = self.answer if isinstance(self.answer, str) else json.dumps(self.answer)
                lines.write(answer.encode() + b"\n")

    def close(self) -> None:
        self._listener.close()


@pytest.fixture
def stand_in(monkeypatch: pytest.MonkeyPatch) -> Iterator[StandIn]:
    app = StandIn()
    monkeypatch.setenv(windows_app.PORT_VARIABLE, str(app.port))
    monkeypatch.setenv(windows_app.TOKEN_VARIABLE, TOKEN)
    yield app
    app.close()


async def call(client: Client, tool: str, **arguments: Any) -> Any:
    result = await client.call_tool(tool, arguments)
    assert not result.is_error, result.content
    assert result.structured_content is not None
    return result.structured_content


async def refused(client: Client, tool: str, **arguments: Any) -> tuple[str, Any]:
    result = await client.call_tool(tool, arguments)
    assert result.is_error
    message = result.content[0]
    assert isinstance(message, TextContent)
    return message.text, (result.structured_content or {}).get("reason")


@pytest.mark.parametrize(("port", "token"), [(None, None), ("", TOKEN), ("8790", ""), ("not a port", TOKEN)])
async def test_without_a_valid_address_the_server_has_no_windows_app(
    monkeypatch: pytest.MonkeyPatch, port: str | None, token: str | None
) -> None:
    for var, value in ((windows_app.PORT_VARIABLE, port), (windows_app.TOKEN_VARIABLE, token)):
        if value is None:
            monkeypatch.delenv(var, raising=False)
        else:
            monkeypatch.setenv(var, value)
    async with Client(lib.app_server().server) as client:
        assert windows_app.PORT_VARIABLE not in os.environ
        assert await call(client, "read_windows_app") == {"windows_app": None}
        if port is None:
            for tool in TOOLS[1:]:
                message, reason = await refused(client, tool, **ARGUMENTS.get(tool, {}))
                assert "is not what started this server" in message
                assert reason == "no-windows-app"


async def test_nothing_the_server_starts_inherits_where_the_windows_app_listens(stand_in: StandIn) -> None:
    app_server = lib.app_server()
    assert windows_app.PORT_VARIABLE not in os.environ
    assert windows_app.TOKEN_VARIABLE not in os.environ
    async with Client(app_server.server) as client:
        assert await call(client, "read_windows_app") == {"windows_app": STATE}
    assert stand_in.asked == [{"token": TOKEN, "do": "state"}]


async def test_settings_updates_and_skills_round_trip_with_token(stand_in: StandIn) -> None:
    async with Client(lib.app_server().server) as client:
        assert await call(client, "read_windows_app") == {"windows_app": STATE}

        stand_in.answer = {"ok": True, "state": {**STATE, "start_at_sign_in": True}}
        assert (await call(client, "change_windows_app", start_at_sign_in=True))["start_at_sign_in"] is True
        await call(client, "change_windows_app")

        stand_in.answer = {"ok": True, "state": {**STATE, "update": "0.6.0"}}
        assert (await call(client, "check_for_update"))["update"] == "0.6.0"
        stand_in.answer = {"ok": True, "state": {**STATE, "update": "0.6.0", "updating": True}}
        assert (await call(client, "install_update"))["updating"] is True
        stand_in.answer = {"ok": True, "state": STATE}
        assert await call(client, "install_agent_provider", agent_provider="claude") == STATE

        stand_in.answer = {"ok": True, "agents": AGENTS}
        assert await call(client, "list_skill_agents") == AGENTS
        skill = {"agents": ["Claude Code", "Codex"], "mode": "copy"}
        stand_in.answer = {"ok": True, "state": {**STATE, "skill": skill}}
        assert (await call(client, "install_skill", agents=["claude-code"], mode="copy"))["skill"] == skill
        stand_in.answer = {"ok": True, "state": STATE}
        assert (await call(client, "remove_skill"))["skill"] is None

    assert stand_in.asked == [
        {"token": TOKEN, "do": "state"},
        {"token": TOKEN, "do": "set", "start_at_sign_in": True},
        {"token": TOKEN, "do": "set"},
        {"token": TOKEN, "do": "check_for_update"},
        {"token": TOKEN, "do": "install_update"},
        {"token": TOKEN, "do": "install_agent_provider", "agent_provider": "claude"},
        {"token": TOKEN, "do": "list_agents"},
        {"token": TOKEN, "do": "install_skill", "agents": ["claude-code"], "mode": "copy"},
        {"token": TOKEN, "do": "remove_skill"},
    ]


@pytest.mark.parametrize(
    ("tool", "arguments", "answer", "expected"),
    [
        (
            "install_agent_provider",
            {"agent_provider": "claude"},
            {"ok": False, "error": "Already installed."},
            "Already installed.",
        ),
        ("list_skill_agents", {}, {"ok": True, "agents": {"agents": "all"}}, "could not be read"),
        ("read_windows_app", {}, "not json", "could not be read"),
        ("read_windows_app", {}, '{"ok": true, "state": {"version": 1}}', "could not be read"),
    ],
)
async def test_windows_app_errors_and_malformed_answers_are_reported(
    stand_in: StandIn, tool: str, arguments: dict[str, Any], answer: Any, expected: str
) -> None:
    stand_in.answer = answer
    async with Client(lib.app_server().server) as client:
        message, _ = await refused(client, tool, **arguments)
        assert expected in message


async def test_a_windows_app_that_is_gone_is_reported(stand_in: StandIn) -> None:
    stand_in.close()
    async with Client(lib.app_server().server) as client:
        message, _ = await refused(client, "check_for_update")
        assert "did not answer" in message
