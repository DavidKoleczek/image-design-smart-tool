"""View tools for settings, config, workspace state, workspace switching, keys, and providers."""

import asyncio
from pathlib import Path
from typing import Any

from mcp.types import CallToolResult, Tool

from image_design.capabilities.app import library
from image_design.capabilities.app.settings import read_app_settings, read_app_state, save_app_settings, save_app_state
from image_design.capabilities.app.showing import Showing, Shown
from image_design.capabilities.app.tools import APP_ONLY, SHOWN
from image_design.capabilities.app.view_tools.registry import ViewTool, structured_result
from image_design.capabilities.app.workspaces import default_folder, make_workspace
from image_design.schemas import AppFolders

CHOOSE_WORKSPACE_TITLE = "Choose a workspace, your project's top-level folder"
NEW_WORKSPACE_TITLE = "Choose or make a folder for the new workspace"
WORKSPACE_INSTEAD = "start the app on the folder instead, with `image-design app --workspace <folder>`"
ENTER_KEY_TITLE = "Image Design: OpenAI API key"
ENTER_KEY_LABEL = "Paste your OpenAI API key. It is saved in this computer's credential store."


async def _read_openai_key(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    status = await asyncio.to_thread(showing.providers.openai_api_key_status)
    return structured_result(status.model_dump(mode="json"))


async def _enter_openai_key(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    # Typed on this machine and kept here: the key is in no message between the view, its host, and this.
    entered = await showing.in_dialog(lambda: showing.platform.ask_secret(ENTER_KEY_TITLE, ENTER_KEY_LABEL))
    if entered is not None:
        await asyncio.to_thread(showing.providers.save_openai_api_key, entered)
    status = await asyncio.to_thread(showing.providers.openai_api_key_status)
    return structured_result({**status.model_dump(mode="json"), "entered": entered is not None})


async def _clear_openai_key(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    await asyncio.to_thread(showing.providers.clear_openai_api_key)
    status = await asyncio.to_thread(showing.providers.openai_api_key_status)
    return structured_result(status.model_dump(mode="json"))


async def _read_settings(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    settings = await asyncio.to_thread(read_app_settings, showing.platform.settings_path)
    return structured_result(settings.model_dump(mode="json"))


async def _save_settings(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    settings = await asyncio.to_thread(save_app_settings, arguments["settings"], showing.platform.settings_path)
    return structured_result(settings.model_dump(mode="json"))


async def _read_config(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    config = await asyncio.to_thread(showing.providers.read_config)
    return structured_result(config.model_dump(mode="json"))


async def _update_config(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    config = await asyncio.to_thread(showing.providers.update_config, arguments.get("design_image_models"))
    return structured_result(config.model_dump(mode="json"))


async def _read_state(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    state = await asyncio.to_thread(read_app_state, shown.data)
    return structured_result(state.model_dump(mode="json"))


async def _save_state(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    state = await asyncio.to_thread(save_app_state, arguments["state"], shown.data)
    await asyncio.to_thread(library.clear_unpinned, shown.data, state.pins)
    return structured_result(state.model_dump(mode="json"))


async def _read_workspaces(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    workspaces = await asyncio.to_thread(showing.workspaces)
    return structured_result(workspaces.model_dump(mode="json"))


async def _open_workspace(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    await asyncio.to_thread(showing.switch, Path(arguments["path"]))
    await asyncio.to_thread(showing.record_workspace)
    workspaces = await asyncio.to_thread(showing.workspaces)
    return structured_result(workspaces.model_dump(mode="json"))


async def _choose_workspace(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    new = bool(arguments.get("new"))
    title = NEW_WORKSPACE_TITLE if new else CHOOSE_WORKSPACE_TITLE
    folder = await showing.in_dialog(
        lambda: showing.platform.choose_folder(
            default_folder(showing.workspace, showing.platform.workspaces_path), title, WORKSPACE_INSTEAD, not new
        )
    )
    if folder and new:
        await asyncio.to_thread(make_workspace, folder)
    return structured_result({"path": str(folder.resolve()) if folder else None})


async def _forget_workspace(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    workspaces = await asyncio.to_thread(showing.forget_workspace, Path(arguments["path"]))
    return structured_result(workspaces.model_dump(mode="json"))


async def _read_folders(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    return structured_result(AppFolders(settings=showing.platform.settings_path.parent).model_dump(mode="json"))


async def _open_folder(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    folder = showing.platform.settings_path.parent
    await asyncio.to_thread(folder.mkdir, parents=True, exist_ok=True)
    await asyncio.to_thread(showing.platform.show_in_file_manager, folder)
    return structured_result({"opened": str(folder)})


async def _list_image_providers(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    image_providers = await asyncio.to_thread(showing.providers.list_image_providers)
    return structured_result(image_providers.model_dump(mode="json"))


async def _sign_in_elevenlabs(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    await showing.in_dialog(showing.providers.sign_in_elevenlabs)
    image_providers = await asyncio.to_thread(showing.providers.list_image_providers)
    return structured_result(image_providers.model_dump(mode="json"))


async def _list_agent_providers(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    providers = await asyncio.to_thread(showing.providers.list_agent_providers)
    return structured_result(providers.model_dump(mode="json"))


TOOLS: list[ViewTool] = [
    ViewTool(
        Tool(
            name="read_openai_key",
            description="Where the OpenAI API key comes from: the environment, the platform's credential store, or "
            "nowhere. Never the key itself. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_read_openai_key,
    ),
    ViewTool(
        Tool(
            name="enter_openai_key",
            description="Ask the person to type their OpenAI API key into a window on this machine, and save it in "
            "the platform's credential store. The key is not an argument and is not returned, so it passes through "
            "no host. Returns where the key comes from now, and whether one was entered. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_enter_openai_key,
    ),
    ViewTool(
        Tool(
            name="clear_openai_key",
            description="Forget the OpenAI API key saved in the platform's credential store, and return where the "
            "key comes from now. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_clear_openai_key,
    ),
    ViewTool(
        Tool(
            name="read_app_settings",
            description="How the person set up the app, such as its theme and pane sizes, the same in every "
            "workspace. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_read_settings,
    ),
    ViewTool(
        Tool(
            name="save_app_settings",
            description="Keep how the person set up the app, replacing what was kept, and return it as kept. Called "
            "by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "settings": {"type": "object", "description": "What `read_app_settings` returns, changed"}
                },
                "required": ["settings"],
            },
            _meta=APP_ONLY,
        ),
        anywhere=_save_settings,
    ),
    ViewTool(
        Tool(
            name="read_config",
            description="The person's defaults for the tool, the same in every workspace, such as the order the "
            "image's agent picks an image model in when it is given none. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_read_config,
    ),
    ViewTool(
        Tool(
            name="update_config",
            description="Change the person's defaults for the tool, leaving those not given as they are, and return "
            "them all as kept. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "design_image_models": {
                        "type": "array",
                        "items": {
                            "type": ["object", "string"],
                            "properties": {"provider": {"type": "string"}, "model": {"type": ["string", "null"]}},
                        },
                        "description": "The image models the image's agent picks from, in order, when it is given "
                        "none: each with its image `provider` and its `model`. Those left out follow in the tool's "
                        "own order",
                    }
                },
            },
            _meta=APP_ONLY,
        ),
        anywhere=_update_config,
    ),
    ViewTool(
        Tool(
            name="read_app_state",
            description="What the person last picked in the app for the images in its workspace. Called by the view.",
            input_schema={"type": "object", "properties": {**SHOWN}},
            _meta=APP_ONLY,
        ),
        in_workspace=_read_state,
    ),
    ViewTool(
        Tool(
            name="save_app_state",
            description="Keep what the person last picked in the app for the images in its workspace, replacing what "
            "was kept, and return it as kept. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "state": {"type": "object", "description": "What `read_app_state` returns, changed"},
                    **SHOWN,
                },
                "required": ["state"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_save_state,
    ),
    ViewTool(
        Tool(
            name="read_app_workspaces",
            description="The workspace the app shows, null before one is picked or once its folder is gone, and the "
            "workspaces opened in the app, newest first, each with whether it is still a folder. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_read_workspaces,
    ),
    ViewTool(
        Tool(
            name="open_app_workspace",
            description="Show the images in another workspace, keep it as the one opened last, and return what "
            "`read_app_workspaces` does. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "The project's top-level directory; its .image-design opens the project too",
                    }
                },
                "required": ["path"],
            },
            _meta=APP_ONLY,
        ),
        anywhere=_open_workspace,
    ),
    ViewTool(
        Tool(
            name="choose_app_workspace",
            description="Ask the person in their platform's folder dialog for a workspace, opened beside the one "
            "shown, and return its path, or null when they cancel. Called by the view, which then opens it.",
            input_schema={
                "type": "object",
                "properties": {
                    "new": {
                        "type": "boolean",
                        "description": "True to ask for a new workspace's folder: one picked, or one named there, "
                        "which is made when it does not exist",
                    }
                },
            },
            _meta=APP_ONLY,
        ),
        anywhere=_choose_workspace,
    ),
    ViewTool(
        Tool(
            name="forget_app_workspace",
            description="Drop a workspace from those the app offers to switch to, leaving its folder as it is, and "
            "return what `read_app_workspaces` does. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {"path": {"type": "string", "description": "As `read_app_workspaces` returns it"}},
                "required": ["path"],
            },
            _meta=APP_ONLY,
        ),
        anywhere=_forget_workspace,
    ),
    ViewTool(
        Tool(
            name="read_app_folders",
            description="Where the app keeps the person's settings, the same in every workspace. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_read_folders,
    ),
    ViewTool(
        Tool(
            name="open_app_folder",
            description="Open the folder of the person's settings in the platform's file manager. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {"folder": {"type": "string", "enum": ["settings"]}},
                "required": ["folder"],
            },
            _meta=APP_ONLY,
        ),
        anywhere=_open_folder,
    ),
    ViewTool(
        Tool(
            name="list_agent_providers",
            description="Each agent provider, whether it is installed, and whether and how it is signed in. Called "
            "by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_list_agent_providers,
    ),
    ViewTool(
        Tool(
            name="list_image_providers",
            description="Each image provider, and whether an image can be made there from this machine. Called by "
            "the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_list_image_providers,
    ),
    ViewTool(
        Tool(
            name="sign_in_elevenlabs",
            description="Have the person sign in to ElevenLabs, in a window on the machine this server runs on, and "
            "return the image providers once they have. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_sign_in_elevenlabs,
    ),
]
