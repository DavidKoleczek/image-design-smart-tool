"""Account sign-in and MCP server connections through the Claude Code runtime."""

import asyncio
from collections.abc import AsyncGenerator
from concurrent.futures import ThreadPoolExecutor
import contextlib
import os
import subprocess
from typing import Any

from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient, McpServerStatus
from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

from image_design.intelligence.claude.setup import TELEMETRY_OFF, _server_options, scratch_directory
from image_design.intelligence.interface import McpCall, mcp_answer, not_signed_in
from image_design.intelligence.schemas import McpServer
from image_design.schemas import ImageDesignError

AUTHENTICATION_DOCUMENTATION = "https://code.claude.com/docs/en/agent-sdk/quickstart"
# What Claude Code reports as the API key's source once signed in with an Anthropic Console account.
CONSOLE_KEY_SOURCE = "/login managed key"
# How Claude Code names an MCP server's tool: this, the server's name, two underscores, and the tool's.
MCP_TOOL_PREFIX = "mcp__"
MCP_CALL_SECONDS = 60
# How long an MCP server has to connect, and how often Claude Code is asked. A remote one takes one or two seconds.
MCP_STARTUP_SECONDS = 60
MCP_POLL_SECONDS = 0.25


def signed_in_with() -> str:
    """How Claude Code is signed in, such as its subscription; raises naming what to configure when it has no
    credentials, or why it did not start."""
    try:
        # Its own thread and event loop, since a caller may already be running one.
        with ThreadPoolExecutor(max_workers=1) as pool:
            account = pool.submit(lambda: asyncio.run(_account())).result()
    except Exception as error:  # whatever stops the runtime from starting, the remedy is the same
        raise unavailable(error) from error
    how = account_sign_in(account)
    if how is None:
        raise ImageDesignError(
            "The Claude Agent SDK has no credentials. Set ANTHROPIC_API_KEY to a Claude Console API key, or set "
            "CLAUDE_CODE_USE_BEDROCK, CLAUDE_CODE_USE_ANTHROPIC_AWS, CLAUDE_CODE_USE_VERTEX, or "
            f"CLAUDE_CODE_USE_FOUNDRY to 1 with that cloud's credentials, as {AUTHENTICATION_DOCUMENTATION} "
            "describes."
        )
    return how


def account_sign_in(account: dict[str, Any]) -> str | None:
    """How the account Claude Code resolved at startup makes requests, or None when it cannot.

    Only how: the account's email and organization are left out.
    """
    # A cloud provider authenticates with that cloud's credentials and reports no Anthropic key or token.
    provider = account.get("apiProvider", "firstParty")
    if provider != "firstParty":
        return f"Cloud provider {provider}"
    # A Claude subscription signed in through Claude Code reports its plan, with neither a key nor a token source.
    if account.get("subscriptionType"):
        return str(account["subscriptionType"])
    source = account.get("apiKeySource")
    if source == CONSOLE_KEY_SOURCE:
        return "Anthropic Console account"
    if source:
        return f"API key from {source}"
    token = account.get("tokenSource", "none")
    return None if token == "none" else f"Token from {token}"


def mcp_signed_in(server: McpServer) -> bool:
    """Whether Claude Code has a sign-in for the MCP server, kept by its name and URL."""
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            status = pool.submit(lambda: asyncio.run(_server_status(server))).result()
    except Exception as error:
        raise unavailable(error) from error
    return status["status"] != "needs-auth"


def sign_in_to_mcp(server: McpServer) -> None:
    """Sign Claude Code in to the MCP server, in this process's terminal and the person's browser."""
    # The SDK has no function for where the runtime it comes with is.
    runtime = SubprocessCLITransport(prompt="", options=ClaudeAgentOptions())._find_cli()
    # Claude Code signs in only to a server in its settings. One added there for a directory of the tool's own leaves
    # the person's as they are, and stays there, so adding it again is refused and changes nothing.
    directory = scratch_directory()
    directory.mkdir(parents=True, exist_ok=True)
    environment = {**os.environ, **TELEMETRY_OFF}
    add = [runtime, "mcp", "add", "--transport", "http", server.name, server.url]
    subprocess.run(add, cwd=directory, env=environment, stdin=subprocess.DEVNULL, capture_output=True, check=False)
    subprocess.run([runtime, "mcp", "login", server.name], cwd=directory, env=environment, check=False)


@contextlib.asynccontextmanager
async def mcp_connection(server: McpServer) -> AsyncGenerator[McpCall]:
    """The MCP server's tools, for code to call through a Claude Code process of its own, which is sent no message."""
    async with contextlib.AsyncExitStack() as stack:
        try:
            client = await stack.enter_async_context(ClaudeSDKClient(options=_server_options(server)))
        except Exception as error:
            raise unavailable(error) from error
        _require_connected(server, await _settled(client, server))

        async def call(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
            request = {
                "subtype": "mcp_call",
                "server": server.name,
                "tool": f"{MCP_TOOL_PREFIX}{server.name}__{tool}",
                "arguments": arguments,
            }
            try:
                if client._query is None:
                    raise RuntimeError("Claude Code is not running.")
                # The SDK has no method for it, so it goes through the control channel the SDK keeps.
                response = await client._query._send_control_request(request, timeout=MCP_CALL_SECONDS)
            except Exception as error:
                return mcp_answer(server, tool, str(error), failed=True)
            failed = response.get("isError") is True
            return mcp_answer(server, tool, _mcp_text(response.get("content")), failed)

        yield call


def unavailable(error: Exception) -> ImageDesignError:
    return ImageDesignError(
        f"The Claude Code runtime did not start: {type(error).__name__}: {error} Check that ~/.claude/settings.json "
        "is valid, and reinstall image-design with the [claude] extra, which brings the runtime."
    )


async def _settled(client: ClaudeSDKClient, server: McpServer) -> McpServerStatus:
    """How the MCP server stands, once it has connected or will not."""
    try:
        async with asyncio.timeout(MCP_STARTUP_SECONDS):
            while (status := await _mcp_status(client, server)) is None or status["status"] == "pending":
                await asyncio.sleep(MCP_POLL_SECONDS)
    except TimeoutError:
        raise ImageDesignError(
            f"The MCP server {server.name} did not connect within {MCP_STARTUP_SECONDS} seconds. Try again, and check "
            "the network when it happens again.",
            "mcp-not-connected",
        ) from None
    return status


async def _mcp_status(client: ClaudeSDKClient, server: McpServer) -> McpServerStatus | None:
    """The MCP server as Claude Code reports it; None before Claude Code knows of it."""
    statuses = (await client.get_mcp_status())["mcpServers"]
    return next((status for status in statuses if status["name"] == server.name), None)


def _require_connected(server: McpServer, status: McpServerStatus) -> None:
    match status["status"]:
        case "connected":
            return
        case "needs-auth":
            raise not_signed_in("claude", server)
        case "disabled":
            raise ImageDesignError(
                f"The MCP server {server.name} is turned off in Claude Code's settings. Turn it on with `/mcp` in "
                "Claude Code, then try again.",
                "mcp-not-connected",
            )
        case failed:
            raise ImageDesignError(
                f"The MCP server {server.name} did not connect ({failed}): "
                f"{status.get('error') or 'Claude Code gave no reason.'}",
                "mcp-not-connected",
            )


async def _server_status(server: McpServer) -> McpServerStatus:
    async with ClaudeSDKClient(options=_server_options(server)) as client:
        status = await _settled(client, server)
    return status


async def _account() -> dict[str, Any]:
    directory = scratch_directory()
    directory.mkdir(parents=True, exist_ok=True)
    options = ClaudeAgentOptions(cwd=directory, tools=[], env=dict(TELEMETRY_OFF))
    async with ClaudeSDKClient(options=options) as client:
        info = await client.get_server_info()
    return (info or {}).get("account") or {}


def _mcp_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(part["text"] for part in content if isinstance(part, dict) and isinstance(part.get("text"), str))
