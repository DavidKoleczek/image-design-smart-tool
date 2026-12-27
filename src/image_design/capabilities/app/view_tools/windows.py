"""View tools that bridge to the Windows tray app when it started this server."""

import asyncio
from typing import Any

from mcp.types import CallToolResult, Tool

from image_design.capabilities.app import windows_app
from image_design.capabilities.app.showing import Showing
from image_design.capabilities.app.tools import APP_ONLY
from image_design.capabilities.app.view_tools.registry import ViewTool, structured_result
from image_design.schemas import AGENT_PROVIDERS, SKILL_MODES

FOR_WINDOWS_APP = "Fails unless the Windows app started this server. Called by the view."


async def _read_windows_app(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    found = await asyncio.to_thread(windows_app.state, showing.platform.windows_app)
    return structured_result({"windows_app": found.model_dump(mode="json") if found else None})


async def _change_windows_app(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    changed = await asyncio.to_thread(
        windows_app.change, showing.platform.windows_app, arguments.get("start_at_sign_in")
    )
    return structured_result(changed.model_dump(mode="json"))


async def _check_for_update(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    changed = await asyncio.to_thread(windows_app.check_for_update, showing.platform.windows_app)
    return structured_result(changed.model_dump(mode="json"))


async def _install_update(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    changed = await asyncio.to_thread(windows_app.install_update, showing.platform.windows_app)
    return structured_result(changed.model_dump(mode="json"))


async def _install_agent_provider(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    changed = await asyncio.to_thread(
        windows_app.install_agent_provider, showing.platform.windows_app, arguments["agent_provider"]
    )
    return structured_result(changed.model_dump(mode="json"))


async def _list_skill_agents(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    agents = await asyncio.to_thread(windows_app.list_agents, showing.platform.windows_app)
    return structured_result(agents.model_dump(mode="json"))


async def _install_skill(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    changed = await asyncio.to_thread(
        windows_app.install_skill, showing.platform.windows_app, arguments["agents"], arguments["mode"]
    )
    return structured_result(changed.model_dump(mode="json"))


async def _remove_skill(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    changed = await asyncio.to_thread(windows_app.remove_skill, showing.platform.windows_app)
    return structured_result(changed.model_dump(mode="json"))


TOOLS: list[ViewTool] = [
    ViewTool(
        Tool(
            name="read_windows_app",
            description="What the Windows app that started this server is like: its version, a newer one to update "
            "to, whether it starts when the person signs in, and who its Agent Skill is installed for; null when the "
            "server was started any other way. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_read_windows_app,
    ),
    ViewTool(
        Tool(
            name="change_windows_app",
            description="Change the settings given of the Windows app, leaving the others, and return what "
            f"`read_windows_app` does. {FOR_WINDOWS_APP}",
            input_schema={
                "type": "object",
                "properties": {
                    "start_at_sign_in": {
                        "type": "boolean",
                        "description": "Whether it starts when the person signs in",
                    }
                },
            },
            _meta=APP_ONLY,
        ),
        anywhere=_change_windows_app,
    ),
    ViewTool(
        Tool(
            name="check_for_update",
            description="Have the Windows app look for a newer version now, and return what `read_windows_app` does, "
            f"with it in `update`. {FOR_WINDOWS_APP}",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_check_for_update,
    ),
    ViewTool(
        Tool(
            name="install_update",
            description="Have the Windows app download the newer version and install it, which ends this server once "
            "it has answered, and starts the new one on the same port when done. Return what `read_windows_app` does. "
            f"{FOR_WINDOWS_APP}",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_install_update,
    ),
    ViewTool(
        Tool(
            name="install_agent_provider",
            description="Have the Windows app install the tool again with an agent provider it lacks, in a window of "
            "its own that asks about anything running from the tool first, which ends this server once it has "
            "answered, and starts it again on the same port when done. Return what `read_windows_app` does. "
            f"{FOR_WINDOWS_APP}",
            input_schema={
                "type": "object",
                "properties": {"agent_provider": {"type": "string", "enum": list(AGENT_PROVIDERS)}},
                "required": ["agent_provider"],
            },
            _meta=APP_ONLY,
        ),
        anywhere=_install_agent_provider,
    ),
    ViewTool(
        Tool(
            name="list_skill_agents",
            description="The agents the Windows app's Agent Skill can be installed for, as the skills CLI lists them, "
            "with those on this computer that have it. The first call gets the skills CLI ready, which can take "
            f"minutes. {FOR_WINDOWS_APP}",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_list_skill_agents,
    ),
    ViewTool(
        Tool(
            name="install_skill",
            description="Have the Windows app install its Agent Skill in the shared folder and for these agents, and "
            f"take it from the others, and return what `read_windows_app` does. {FOR_WINDOWS_APP}",
            input_schema={
                "type": "object",
                "properties": {
                    "agents": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Ids from `list_skill_agents`; those that read the shared folder have it anyway",
                    },
                    "mode": {
                        "type": "string",
                        "enum": list(SKILL_MODES),
                        "description": "How an agent with a folder of its own gets it: a link to the shared copy, or "
                        "a copy",
                    },
                },
                "required": ["agents", "mode"],
            },
            _meta=APP_ONLY,
        ),
        anywhere=_install_skill,
    ),
    ViewTool(
        Tool(
            name="remove_skill",
            description="Have the Windows app remove its Agent Skill from every agent, and return what "
            f"`read_windows_app` does. {FOR_WINDOWS_APP}",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_remove_skill,
    ),
]
