"""ElevenLabs's hosted MCP server, the one way the tool reaches ElevenLabs. Each agent provider signs in to it once."""

from collections.abc import AsyncGenerator
import contextlib

from image_design.intelligence.interface import McpCall, installed, mcp_connection, resolve_agent_provider
from image_design.intelligence.schemas import McpServer
from image_design.schemas import AGENT_PROVIDERS, ImageDesignError

ELEVENLABS = McpServer(name="elevenlabs", url="https://api.elevenlabs.io/v1/mcp")


@contextlib.asynccontextmanager
async def connection() -> AsyncGenerator[McpCall]:
    """ElevenLabs's tools for code to call, through the first installed agent provider that connects, so a sign-in with
    any one of them is enough. Raises as the first one did when none does."""
    providers = [provider for provider in AGENT_PROVIDERS if installed(provider)] or [resolve_agent_provider()]
    refused: ImageDesignError | None = None
    async with contextlib.AsyncExitStack() as stack:
        for provider in providers:
            try:
                call = await stack.enter_async_context(mcp_connection(provider, ELEVENLABS))
            except ImageDesignError as error:
                refused = refused or error
                continue
            yield call
            return
        if refused is not None:
            raise refused
