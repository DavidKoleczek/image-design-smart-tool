"""Shared types, result builders, and schema fragments for the app view's MCP tools."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import json
from typing import Any

from mcp.types import CallToolResult, TextContent, Tool

from image_design.capabilities.app.showing import Showing, Shown

AnywhereHandler = Callable[[Showing, dict[str, Any]], Awaitable[CallToolResult]]
WorkspaceHandler = Callable[[Showing, dict[str, Any], Shown], Awaitable[CallToolResult]]

IMAGE_NAME = {"type": "string", "description": "The image's path in .image-design, such as concepts/cactus.png"}
UPLOAD = {"type": "string", "description": "An upload's id: 16 to 64 lowercase hex digits the view makes up"}
DROP_INSTEAD = "drop or paste the images onto the app instead"


@dataclass(frozen=True)
class ViewTool:
    """One app-only MCP tool paired with its handler."""

    tool: Tool
    anywhere: AnywhereHandler | None = None
    in_workspace: WorkspaceHandler | None = None


def text_result(text: str) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=text)])


def structured_result(structured: dict[str, Any]) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=json.dumps(structured))], structured_content=structured
    )
