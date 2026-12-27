"""View tools for uploads and the reference library."""

import asyncio
from pathlib import Path
from typing import Any

from mcp.types import CallToolResult, Tool

from image_design.capabilities.app import library, uploads
from image_design.capabilities.app.settings import read_app_state
from image_design.capabilities.app.showing import Showing, Shown
from image_design.capabilities.app.tools import APP_ONLY, SHOWN
from image_design.capabilities.app.view_tools.registry import DROP_INSTEAD, UPLOAD, ViewTool, structured_result

CHOOSE_FILES_TITLE = "Choose reference images"
CHOOSE_FOLDER_TITLE = "Choose a folder to pin"


async def _upload_file(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    received = await asyncio.to_thread(
        uploads.receive, arguments["upload"], arguments["name"], arguments["offset"], arguments["data"]
    )
    showing.uploads.add(arguments["upload"])
    return structured_result({"received": received})


async def _read_library(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    state = await asyncio.to_thread(read_app_state, shown.data)
    found = await asyncio.to_thread(library.read_library, shown.data, state)
    return structured_result(found.model_dump(mode="json"))


async def _list_folder(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    page = await asyncio.to_thread(showing.pinned_folder, Path(arguments["path"]), arguments.get("after"), shown.data)
    return structured_result(page.model_dump(mode="json"))


async def _choose_files(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    folder = arguments.get("folder")
    chosen = await showing.in_dialog(
        lambda: showing.platform.choose_files(
            Path(folder) if folder else showing.dialog_folder(shown.root), CHOOSE_FILES_TITLE, DROP_INSTEAD
        )
    )
    if chosen:
        showing.last_folder = chosen[0].parent
        showing.chosen.update(chosen)
    return structured_result({"entries": await asyncio.to_thread(showing.entries, chosen)})


async def _choose_folder(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    picked = await showing.in_dialog(
        lambda: showing.platform.choose_folder(
            showing.dialog_folder(shown.root), CHOOSE_FOLDER_TITLE, DROP_INSTEAD, True
        )
    )
    return structured_result({"path": str(picked) if picked else None})


async def _keep_reference(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    kept = await asyncio.to_thread(showing.keep_upload, arguments["upload"], shown.data)
    return structured_result(kept.model_dump(mode="json"))


TOOLS: list[ViewTool] = [
    ViewTool(
        Tool(
            name="upload_file",
            description="Send a piece of a file for a request or `import_image` to take: a reference dropped or "
            "pasted into the app, an image file dropped on Your images, or the mask painted in it. Returns how much "
            "of the file has arrived. An upload nothing takes is cleared when the app closes. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "upload": UPLOAD,
                    "name": {"type": "string", "description": "The file's name"},
                    "offset": {"type": "integer", "description": "Where in the file this piece starts"},
                    "data": {"type": "string", "description": "The piece, as base64"},
                },
                "required": ["upload", "name", "offset", "data"],
            },
            _meta=APP_ONLY,
        ),
        anywhere=_upload_file,
    ),
    ViewTool(
        Tool(
            name="read_reference_library",
            description="The references the app offers besides the images in its workspace: what the person pinned, "
            "and what requests sent from the app were given before. Called by the view.",
            input_schema={"type": "object", "properties": {**SHOWN}},
            _meta=APP_ONLY,
        ),
        in_workspace=_read_library,
    ),
    ViewTool(
        Tool(
            name="list_reference_folder",
            description="A page of the images in a folder the person pinned to show its files and in the folders in "
            "it, leaving out what is hidden. Returns them, each with the folder it is in, and `after` for the next "
            "page, or none once every image is listed. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "The pinned folder's path"},
                    "after": {
                        "type": "string",
                        "description": "The `after` an earlier page returned, to list what follows it. Omit it for "
                        "the first",
                    },
                    **SHOWN,
                },
                "required": ["path"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_list_folder,
    ),
    ViewTool(
        Tool(
            name="choose_reference_files",
            description="Ask the person for image files in their platform's file dialog, and return those they chose, "
            "which the app then offers as references. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "folder": {
                        "type": "string",
                        "description": "Where the dialog opens. Omit it for where files were last chosen from",
                    },
                    **SHOWN,
                },
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_choose_files,
    ),
    ViewTool(
        Tool(
            name="choose_reference_folder",
            description="Ask the person for a folder to pin in their platform's folder dialog, and return its path, "
            "or none when they cancel. Called by the view.",
            input_schema={"type": "object", "properties": {**SHOWN}},
            _meta=APP_ONLY,
        ),
        in_workspace=_choose_folder,
    ),
    ViewTool(
        Tool(
            name="keep_reference",
            description="Keep an uploaded image with the app's state for its workspace, so it can be pinned, and "
            "return it as the app offers it. It is cleared once the app's state is saved without it among the pins. "
            "Called by the view.",
            input_schema={"type": "object", "properties": {"upload": UPLOAD, **SHOWN}, "required": ["upload"]},
            _meta=APP_ONLY,
        ),
        in_workspace=_keep_reference,
    ),
]
