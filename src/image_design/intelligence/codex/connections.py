"""Account sign-in and MCP server connections through the Codex runtime."""

import asyncio
from collections.abc import AsyncGenerator
from concurrent.futures import ThreadPoolExecutor
import contextlib
import subprocess
from typing import Any

from codex_cli_bin import bundled_codex_path
from openai_codex import AsyncCodex, CodexConfig
from openai_codex.generated.v2_all import (
    ListMcpServerStatusResponse,
    McpAuthStatus,
    McpServerConnectionStatus,
    McpServerStatus,
    McpServerToolCallResponse,
)
from openai_codex.types import GetAccountResponse

from image_design.intelligence.codex.items import content_text
from image_design.intelligence.codex.setup import TELEMETRY_OFF, _server_overrides
from image_design.intelligence.interface import McpCall, mcp_answer, not_signed_in, state_directory
from image_design.intelligence.schemas import McpServer
from image_design.schemas import ImageDesignError

SIGN_IN_DOCUMENTATION = "https://developers.openai.com/codex/auth"
# How each kind of account Codex reports makes requests; a ChatGPT account's email is left out.
ACCOUNT_KINDS = {"chatgpt": "ChatGPT", "apiKey": "API key", "amazonBedrock": "Amazon Bedrock", "gcp": "Google Cloud"}
MCP_STATUS_METHOD = "mcpServerStatus/list"
MCP_CALL_METHOD = "mcpServer/tool/call"
MCP_CALL_SECONDS = 60
# How long an MCP server has to connect, and how often Codex is asked. A remote one takes two or three seconds.
MCP_STARTUP_SECONDS = 60
MCP_POLL_SECONDS = 0.25
MCP_WAITING = (None, McpServerConnectionStatus.not_started, McpServerConnectionStatus.starting)


def signed_in_with() -> str:
    """How Codex is signed in, such as with ChatGPT; raises naming how to sign in when it is not, or why it did not
    start."""
    try:
        # In a thread of its own, since a caller in an event loop cannot run another in its own thread.
        with ThreadPoolExecutor(max_workers=1) as executor:
            account = executor.submit(_account).result()
    except Exception as error:  # whatever stops the runtime from starting, the remedy is the same
        raise unavailable(error) from None
    how = account_sign_in(account)
    if how is None:
        raise ImageDesignError(
            "Codex is not signed in. Install the Codex CLI and run `codex login`, with ChatGPT or an API key as "
            f"{SIGN_IN_DOCUMENTATION} describes."
        )
    return how


def account_sign_in(account: GetAccountResponse) -> str | None:
    """How the account Codex reports makes requests, or None when it cannot."""
    if account.account is None:
        # A model provider configured in config.toml in place of OpenAI's needs no sign-in.
        return None if account.requires_openai_auth else "Model provider in config.toml"
    kind = account.account.root.type
    return ACCOUNT_KINDS.get(kind, kind)


def require_chatgpt(response: GetAccountResponse) -> None:
    """Raise unless Codex is signed in with ChatGPT, which a run that may make images needs."""
    account = response.account.root if response.account is not None else None
    if account is not None and account.type == "chatgpt":
        return
    if account is None:
        signed_in = "is not signed in"
    elif account.type == "apiKey":
        signed_in = "is signed in with an API key"
    else:
        signed_in = f"is signed in with {account.type}"
    raise ImageDesignError(
        f"Codex {signed_in}. It makes images only with a ChatGPT sign-in, so they count against the ChatGPT plan "
        f"rather than being billed to an API key. Run `codex login` and sign in with ChatGPT, as "
        f"{SIGN_IN_DOCUMENTATION} describes.",
        "not-set-up",
    )


def mcp_signed_in(server: McpServer) -> bool:
    """Whether Codex has a sign-in for the MCP server, kept by its name and URL."""
    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            status = executor.submit(lambda: asyncio.run(_server_status(server))).result()
    except Exception as error:
        raise unavailable(error) from None
    return status is not None and status.auth_status != McpAuthStatus.not_logged_in


def sign_in_to_mcp(server: McpServer) -> None:
    """Sign Codex in to the MCP server, in this process's terminal and the person's browser. It changes nothing in the
    person's config."""
    overrides = (*TELEMETRY_OFF, f"mcp_servers.{server.name}.url={server.url}")
    options = [part for override in overrides for part in ("-c", override)]
    subprocess.run([bundled_codex_path(), *options, "mcp", "login", server.name], check=False)


@contextlib.asynccontextmanager
async def mcp_connection(server: McpServer) -> AsyncGenerator[McpCall]:
    """The MCP server's tools, for code to call through a Codex runtime of its own, where no turn runs."""
    directory = state_directory("codex")
    directory.mkdir(parents=True, exist_ok=True)
    async with contextlib.AsyncExitStack() as stack:
        try:
            config = CodexConfig(config_overrides=TELEMETRY_OFF + _server_overrides(server))
            codex = await stack.enter_async_context(AsyncCodex(config))
            # Codex connects to MCP servers for a thread. This one is kept nowhere, and trusted for the reason a run's is.
            thread = await codex.thread_start(
                cwd=str(directory),
                ephemeral=True,
                config={"projects": {str(directory): {"trust_level": "trusted"}}},
            )
        except Exception as error:
            raise unavailable(error) from error
        await _connected(codex, server, thread.id)

        async def call(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
            params: dict[str, Any] = {
                "server": server.name,
                "threadId": thread.id,
                "tool": tool,
                "arguments": arguments,
            }
            try:
                async with asyncio.timeout(MCP_CALL_SECONDS):
                    # The SDK has no method for it, so it goes through the client the SDK keeps.
                    response = await codex._client.request(
                        MCP_CALL_METHOD, params, response_model=McpServerToolCallResponse
                    )
            except Exception as error:
                return mcp_answer(server, tool, f"{type(error).__name__}: {error}", failed=True)
            return mcp_answer(server, tool, content_text(response.content), failed=response.is_error is True)

        yield call


def unavailable(error: Exception) -> ImageDesignError:
    return ImageDesignError(
        f"The Codex runtime did not start: {type(error).__name__}: {error} Check that ~/.codex/config.toml is valid, "
        "and reinstall image-design with the [codex] extra, which brings the runtime."
    )


async def _connected(codex: AsyncCodex, server: McpServer, thread_id: str) -> None:
    """Wait until the thread's MCP server is connected; raise naming what to do when it will not connect."""
    try:
        async with asyncio.timeout(MCP_STARTUP_SECONDS):
            while (status := await _mcp_status(codex, server.name, thread_id)) is None or (
                status.runtime_status in MCP_WAITING
            ):
                await asyncio.sleep(MCP_POLL_SECONDS)
    except TimeoutError:
        raise ImageDesignError(
            f"The MCP server {server.name} did not connect within {MCP_STARTUP_SECONDS} seconds. Try again, and check "
            "the network when it happens again.",
            "mcp-not-connected",
        ) from None
    match status.runtime_status:
        case McpServerConnectionStatus.connected:
            return
        case McpServerConnectionStatus.authentication_required:
            raise not_signed_in("codex", server)
        case runtime:
            raise ImageDesignError(
                f"The MCP server {server.name} did not connect ({runtime.value}): "
                f"{status.tools_error or 'Codex gave no reason.'}",
                "mcp-not-connected",
            )


async def _mcp_status(codex: AsyncCodex, name: str, thread_id: str | None = None) -> McpServerStatus | None:
    """The named MCP server as Codex reports it, for the thread when one is named; None before Codex knows of it."""
    params: dict[str, Any] = {"serverName": name, "detail": "toolsAndAuthOnly"}
    if thread_id is not None:
        params["threadId"] = thread_id
    # The SDK has no method for it, so it goes through the client the SDK keeps.
    response = await codex._client.request(MCP_STATUS_METHOD, params, response_model=ListMcpServerStatusResponse)
    return next((status for status in response.data if status.name == name), None)


async def _server_status(server: McpServer) -> McpServerStatus | None:
    async with AsyncCodex(CodexConfig(config_overrides=TELEMETRY_OFF + _server_overrides(server))) as codex:
        return await _mcp_status(codex, server.name)


def _account() -> GetAccountResponse:
    async def read() -> GetAccountResponse:
        async with AsyncCodex(CodexConfig(config_overrides=TELEMETRY_OFF)) as codex:
            return await codex.account()

    return asyncio.run(read())
