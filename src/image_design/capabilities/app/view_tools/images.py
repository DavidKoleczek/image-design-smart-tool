"""View tools for listing, viewing, organizing, importing, relinking, and inspecting workspace images and folders."""

import asyncio
from pathlib import Path
from typing import Any

from mcp.types import CallToolResult, Tool

from image_design.capabilities.app.settings import show_image
from image_design.capabilities.app.showing import Showing, Shown
from image_design.capabilities.app.tools import APP_ONLY, SHOWN
from image_design.capabilities.app.view_tools.registry import (
    DROP_INSTEAD,
    IMAGE_NAME,
    ViewTool,
    structured_result,
    text_result,
)
from image_design.schemas import ImageImports

NUMBERED = {
    "type": "boolean",
    "description": "When the name is taken, take the next free name like it, such as `cactus (2).png`, and return it",
}
FOLDER_NAME = {"type": "string", "description": "The folder's path in .image-design, such as concepts/drafts"}
INTO_FOLDER = {"type": "string", "description": "The folder of .image-design to bring them into. Omit it for its top"}
IMPORTED = (
    "under a numbered name where its own is taken. Returns the images, the folders made, and why each file that was "
    "refused was, all empty when the person cancels. Called by the view."
)
CHOOSE_IMAGES_TITLE = "Choose images to add"
CHOOSE_IMAGE_FOLDER_TITLE = "Choose a folder of images to add"
FOLDER_INSTEAD = "drop the folder onto Your images instead"


async def _list_images(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    listing = await asyncio.to_thread(showing.list_workspace, shown)
    return structured_result(listing.model_dump(mode="json"))


async def _show_image(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    await asyncio.to_thread(show_image, arguments["name"], shown.data)
    return text_result(f"The app shows {arguments['name']}.")


async def _view_image(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    image = await asyncio.to_thread(
        showing.images.view_image, arguments["name"], arguments.get("version"), None, shown.workspace
    )
    return structured_result(image.model_dump(mode="json"))


async def _move_image(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    image = await asyncio.to_thread(
        showing.images.move_image,
        arguments["name"],
        arguments["new_name"],
        shown.workspace,
        bool(arguments.get("numbered")),
    )
    showing.listing = None
    await asyncio.to_thread(showing.follow_move, arguments["name"].replace("\\", "/"), image.name, shown)
    return structured_result(image.model_dump(mode="json"))


async def _copy_image(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    image = await asyncio.to_thread(
        showing.images.copy_image,
        arguments["name"],
        arguments["new_name"],
        shown.workspace,
        bool(arguments.get("numbered")),
    )
    return structured_result(image.model_dump(mode="json"))


async def _import_image(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    image = await asyncio.to_thread(showing.import_upload, arguments, shown)
    return structured_result(image.model_dump(mode="json"))


async def _imported(showing: Showing, chosen: list[Path], folder: str | None, shown: Shown) -> CallToolResult:
    if not chosen:
        return structured_result(ImageImports(images=[], folders=[], refused=[]).model_dump(mode="json"))
    imports = await asyncio.to_thread(showing.images.import_images, chosen, folder, shown.workspace)
    return structured_result(imports.model_dump(mode="json"))


async def _choose_images(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    chosen = await showing.in_dialog(
        lambda: showing.platform.choose_files(showing.dialog_folder(shown.root), CHOOSE_IMAGES_TITLE, DROP_INSTEAD)
    )
    if chosen:
        showing.last_folder = chosen[0].parent
    return await _imported(showing, chosen, arguments.get("folder"), shown)


async def _choose_image_folder(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    picked = await showing.in_dialog(
        lambda: showing.platform.choose_folder(
            showing.dialog_folder(shown.root), CHOOSE_IMAGE_FOLDER_TITLE, FOLDER_INSTEAD, True
        )
    )
    if picked is not None:
        showing.last_folder = picked.parent
    return await _imported(showing, [] if picked is None else [picked], arguments.get("folder"), shown)


async def _delete_image(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    await asyncio.to_thread(showing.images.delete_image, arguments["name"], shown.workspace)
    showing.listing = None
    return text_result(f"Deleted {arguments['name']}.")


async def _create_folder(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    made = await asyncio.to_thread(
        showing.images.create_folder, arguments["name"], shown.workspace, bool(arguments.get("numbered"))
    )
    return structured_result({"name": made})


async def _move_folder(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    moved = await asyncio.to_thread(
        showing.images.move_folder,
        arguments["name"],
        arguments["new_name"],
        shown.workspace,
        bool(arguments.get("numbered")),
    )
    showing.listing = None
    await asyncio.to_thread(showing.follow_move, arguments["name"].replace("\\", "/"), moved, shown)
    return structured_result({"name": moved})


async def _delete_folder(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    left = await asyncio.to_thread(showing.images.delete_folder, arguments["name"], shown.workspace)
    showing.listing = None
    return structured_result({"left": left})


async def _relink_image(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    found = await asyncio.to_thread(showing.images.relink_images, [arguments["name"]], shown.workspace)
    for move in found.relinked:
        await asyncio.to_thread(showing.follow_move, move.name, move.new_name, shown)
    showing.listing = showing.relinked = None
    return structured_result(found.model_dump(mode="json"))


async def _restore_version(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    image = await asyncio.to_thread(
        showing.images.restore_image_version, arguments["name"], arguments["version"], shown.workspace
    )
    return structured_result(image.model_dump(mode="json"))


async def _read_activity(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    activity = await asyncio.to_thread(
        showing.images.read_image_activity, arguments["name"], shown.workspace, arguments.get("after")
    )
    return structured_result(activity.model_dump(mode="json"))


async def _show_in_file_manager(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    target = showing.in_directory(arguments.get("name"), shown.root)
    await asyncio.to_thread(showing.platform.show_in_file_manager, target)
    return text_result(f"Showed {target} in the file manager.")


TOOLS: list[ViewTool] = [
    ViewTool(
        Tool(
            name="list_images",
            description="The images in the app's workspace, in name order, with their versions and how their last "
            "runs went, its folders, and the image the app showed last. An image whose file was moved outside the app "
            "is first kept under the name its file has, when that file is certainly its own. Called by the view.",
            input_schema={"type": "object", "properties": {**SHOWN}},
            _meta=APP_ONLY,
        ),
        in_workspace=_list_images,
    ),
    ViewTool(
        Tool(
            name="show_image",
            description="Record the image the person is looking at, which the app opens on next time. Called by the "
            "view.",
            input_schema={"type": "object", "properties": {"name": IMAGE_NAME, **SHOWN}, "required": ["name"]},
            _meta=APP_ONLY,
        ),
        in_workspace=_show_image,
    ),
    ViewTool(
        Tool(
            name="view_image",
            description="An image with its versions, and its file or one of its versions frame by frame, with how "
            "long each frame shows. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": IMAGE_NAME,
                    "version": {
                        "type": "string",
                        "description": "The version to view, such as v2. Omit it for the file",
                    },
                    **SHOWN,
                },
                "required": ["name"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_view_image,
    ),
    ViewTool(
        Tool(
            name="move_image",
            description="Rename an image, or move it to another folder of .image-design, and return it there. It "
            "keeps its versions. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": IMAGE_NAME,
                    "new_name": {
                        "type": "string",
                        "description": "Its new path in .image-design, with the same extension",
                    },
                    "numbered": NUMBERED,
                    **SHOWN,
                },
                "required": ["name", "new_name"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_move_image,
    ),
    ViewTool(
        Tool(
            name="copy_image",
            description="Make another image with a copy of an image's file and of everything kept for it, and return "
            "the copy. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": IMAGE_NAME,
                    "new_name": {
                        "type": "string",
                        "description": "The copy's path in .image-design, with the same extension",
                    },
                    "numbered": NUMBERED,
                    **SHOWN,
                },
                "required": ["name", "new_name"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_copy_image,
    ),
    ViewTool(
        Tool(
            name="import_image",
            description="Bring a file sent with `upload_file` into the app's workspace as a new image, under the "
            "file's own name, and return the image. The upload is cleared. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "upload": {"type": "string", "description": "The upload holding the image file"},
                    "folder": INTO_FOLDER,
                    "numbered": NUMBERED,
                    **SHOWN,
                },
                "required": ["upload"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_import_image,
    ),
    ViewTool(
        Tool(
            name="choose_image_files",
            description="Ask the person for image files in their platform's file dialog, and bring each into the "
            f"app's workspace as a new image, {IMPORTED}",
            input_schema={"type": "object", "properties": {"folder": INTO_FOLDER, **SHOWN}},
            _meta=APP_ONLY,
        ),
        in_workspace=_choose_images,
    ),
    ViewTool(
        Tool(
            name="choose_image_folder",
            description="Ask the person for a folder in their platform's folder dialog, and bring it into the app's "
            "workspace under its own name, with the folders in it and each image in them as a new image, leaving out "
            f"other files and what is hidden, {IMPORTED}",
            input_schema={"type": "object", "properties": {"folder": INTO_FOLDER, **SHOWN}},
            _meta=APP_ONLY,
        ),
        in_workspace=_choose_image_folder,
    ),
    ViewTool(
        Tool(
            name="delete_image",
            description="Delete an image's file and everything kept for it, stopping a run working on it first. "
            "Called by the view.",
            input_schema={"type": "object", "properties": {"name": IMAGE_NAME, **SHOWN}, "required": ["name"]},
            _meta=APP_ONLY,
        ),
        in_workspace=_delete_image,
    ),
    ViewTool(
        Tool(
            name="create_folder",
            description="Make a folder in the app's workspace, and return its name. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {"name": FOLDER_NAME, "numbered": NUMBERED, **SHOWN},
                "required": ["name"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_create_folder,
    ),
    ViewTool(
        Tool(
            name="move_folder",
            description="Rename a folder, or move it into another, with everything in it, and return its name. Its "
            "images keep their versions. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": FOLDER_NAME,
                    "new_name": {"type": "string", "description": "Its new path in .image-design"},
                    "numbered": NUMBERED,
                    **SHOWN,
                },
                "required": ["name", "new_name"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_move_folder,
    ),
    ViewTool(
        Tool(
            name="delete_folder",
            description="Delete every image in a folder, with everything kept for each, then the folder. Returns the "
            "files in it that are not images, which are left with the folder. Called by the view.",
            input_schema={"type": "object", "properties": {"name": FOLDER_NAME, **SHOWN}, "required": ["name"]},
            _meta=APP_ONLY,
        ),
        in_workspace=_delete_folder,
    ),
    ViewTool(
        Tool(
            name="relink_image",
            description="Keep an image that has no file under the name of the file that is likely its own, one of "
            "those `list_images` returns as `likely`. Called by the view.",
            input_schema={"type": "object", "properties": {"name": IMAGE_NAME, **SHOWN}, "required": ["name"]},
            _meta=APP_ONLY,
        ),
        in_workspace=_relink_image,
    ),
    ViewTool(
        Tool(
            name="restore_image_version",
            description="Put an earlier version of an image back in its file, and return the image. Called by the "
            "view.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": IMAGE_NAME,
                    "version": {"type": "string", "description": "The version's id, such as v2"},
                    **SHOWN,
                },
                "required": ["name", "version"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_restore_version,
    ),
    ViewTool(
        Tool(
            name="read_image_activity",
            description="The history of an image: each run's request, what happened, and how it ended, as the run's "
            "events. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": IMAGE_NAME,
                    "after": {
                        "type": "string",
                        "description": "The cursor of an earlier call, for only what happened since",
                    },
                    **SHOWN,
                },
                "required": ["name"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_read_activity,
    ),
    ViewTool(
        Tool(
            name="show_in_file_manager",
            description="Show an image or a folder of the app's workspace in the platform's file manager: a folder "
            "opened, and an image selected in its folder. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "The image's or folder's path in .image-design. Omit it for .image-design itself",
                    },
                    **SHOWN,
                },
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_show_in_file_manager,
    ),
]
