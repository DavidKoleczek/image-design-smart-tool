"""The app's MCP server: the tool that opens the app, the tools its view calls, and the view as an MCP App resource."""

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
import threading
from typing import Any
import uuid

from mcp import MCPError
from mcp.server import Server, ServerRequestContext
from mcp.server.apps import APP_MIME_TYPE, EXTENSION_ID, client_supports_apps
from mcp.types import (
    INVALID_PARAMS,
    CallToolRequestParams,
    CallToolResult,
    ElicitRequest,
    ElicitRequestURLParams,
    ElicitResult,
    InputRequiredResult,
    ListResourcesResult,
    ListResourceTemplatesResult,
    ListToolsResult,
    PaginatedRequestParams,
    ReadResourceRequestParams,
    ReadResourceResult,
    TextContent,
    TextResourceContents,
)

from image_design.capabilities.app.resources import (
    is_frame_resource,
    is_image_resource,
    is_preview_resource,
    is_reference_resource,
)
from image_design.capabilities.app.server import App, serve_app, view
from image_design.capabilities.app.showing import (
    GenerationCallbacks,
    ImageCallbacks,
    PlatformCallbacks,
    ProviderCallbacks,
    Showing,
    require_shown,
)
from image_design.capabilities.app.tools import (
    FRAME_THUMBNAIL,
    IMAGE_FILE,
    IMAGE_FRAME,
    IMAGE_RESOURCES,
    IMAGE_THUMBNAIL,
    IMAGE_VERSION,
    OPEN_APP,
    REFERENCE,
    REFERENCE_FILE,
    RUN_PREVIEW,
    VIEW,
    VIEW_URI,
)
from image_design.capabilities.app.view_tools import generate, images, references, settings, windows
from image_design.capabilities.app.view_tools.registry import ViewTool, text_result
from image_design.schemas import ImageDesignError
from image_design.shared.images.runs import ImageRun

OPEN_REQUEST = "open"
INSTRUCTIONS = (
    "Image Design has an app where the user sees the images in one workspace, the top-level directory of their "
    "project, whose .image-design holds the images. The user can switch workspaces in the app. Call `open_app` when "
    "they ask for it."
)
ALL_VIEW_TOOLS: list[ViewTool] = [
    *images.TOOLS,
    *generate.TOOLS,
    *references.TOOLS,
    *settings.TOOLS,
    *windows.TOOLS,
]
VIEW_TOOLS = [entry.tool for entry in ALL_VIEW_TOOLS]
VIEW_TOOLS_BY_NAME: dict[str, ViewTool] = {entry.tool.name: entry for entry in ALL_VIEW_TOOLS}


class AppServer:
    """The app's MCP server, and the browser host page once it is open.

    Serve `server` over any MCP transport. Several at once share this state, so the browser host page reaches the
    same server the agent's session does. The capabilities the view calls are passed in, so this stays a surface.
    """

    def __init__(
        self,
        server_name: str,
        version: str,
        workspace: Path | None,
        image_callbacks: ImageCallbacks,
        generation_callbacks: GenerationCallbacks,
        provider_callbacks: ProviderCallbacks,
        platform_callbacks: PlatformCallbacks,
    ) -> None:
        self._showing = Showing(
            workspace,
            image_callbacks,
            generation_callbacks,
            provider_callbacks,
            platform_callbacks,
        )
        self._lock = threading.Lock()
        self._app: App | None = None
        # Whether the client was asked to open the app in the browser, so it is asked once a session.
        self._offered = False
        self.server = Server(
            server_name,
            version=version,
            instructions=INSTRUCTIONS,
            on_list_tools=self._list_tools,
            on_call_tool=self._call_tool_or_explain,
            on_list_resources=self._list_resources,
            on_list_resource_templates=self._list_resource_templates,
            on_read_resource=self._read_resource,
        )
        self.server.extensions[EXTENSION_ID] = {}

    @property
    def workspace(self) -> Path | None:
        return self._showing.workspace

    @workspace.setter
    def workspace(self, value: Path | None) -> None:
        self._showing.workspace = value

    @property
    def settings_path(self) -> Path:
        return self._showing.platform.settings_path

    @property
    def workspaces_path(self) -> Path:
        return self._showing.platform.workspaces_path

    @property
    def _generate(self) -> dict[str, Callable[..., Awaitable[ImageRun]]]:
        return self._showing.generate

    @_generate.setter
    def _generate(self, value: dict[str, Callable[..., Awaitable[ImageRun]]]) -> None:
        self._showing.generate = value

    def open(self, port: int | None = None) -> App:
        """Serve the browser host page, unless it already is, and return it, keeping its workspace as opened last."""
        with self._lock:
            if self._app is None:
                self._app = serve_app(self.server, port)
            app = self._app
        self._showing.record_workspace()
        return app

    def show(self, name: str) -> str:
        """Bring the image up in the app: an open app switches to it, and one opened later opens on it."""
        return self._showing.show_image_name(name)

    def close(self) -> None:
        """Stop serving the browser host page, if it was opened, and clear the uploads no request took."""
        with self._lock:
            if self._app is not None:
                self._app.stop()
                self._app = None
        self._showing.clear_uploads()

    async def _list_tools(
        self, ctx: ServerRequestContext[Any], params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        # Tools only the view calls stay hidden from clients that would show them to the model.
        return ListToolsResult(tools=[OPEN_APP, *VIEW_TOOLS] if client_supports_apps(ctx) else [OPEN_APP])

    async def _list_resources(
        self, ctx: ServerRequestContext[Any], params: PaginatedRequestParams | None
    ) -> ListResourcesResult:
        return ListResourcesResult(resources=[VIEW] if client_supports_apps(ctx) else [])

    async def _list_resource_templates(
        self, ctx: ServerRequestContext[Any], params: PaginatedRequestParams | None
    ) -> ListResourceTemplatesResult:
        templates = IMAGE_RESOURCES if client_supports_apps(ctx) else []
        return ListResourceTemplatesResult(resource_templates=templates)

    async def _read_resource(
        self, ctx: ServerRequestContext[Any], params: ReadResourceRequestParams
    ) -> ReadResourceResult:
        current = self._showing.workspace
        try:
            if params.uri == VIEW_URI:
                contents = TextResourceContents(uri=VIEW_URI, mime_type=APP_MIME_TYPE, text=view())
                return ReadResourceResult(contents=[contents])
            if is_image_resource(params.uri) or is_preview_resource(params.uri) or is_frame_resource(params.uri):
                content = await asyncio.to_thread(self._showing.image_resource, params.uri, current)
                return ReadResourceResult(contents=[content])
            if is_reference_resource(params.uri):
                content = await asyncio.to_thread(self._showing.reference_resource, params.uri, current)
                return ReadResourceResult(contents=[content])
        except ImageDesignError as error:
            raise MCPError(INVALID_PARAMS, str(error)) from None
        raise MCPError(
            INVALID_PARAMS,
            f"'{params.uri}' is not a resource of this server. It has {VIEW_URI}, each image's file at "
            f"{IMAGE_FILE.uri_template}, its versions at {IMAGE_VERSION.uri_template}, small copies of them at "
            f"{IMAGE_THUMBNAIL.uri_template}, their frames at {IMAGE_FRAME.uri_template} and small copies of those at "
            f"{FRAME_THUMBNAIL.uri_template}, the in-progress images of its runs at {RUN_PREVIEW.uri_template}, and "
            f"the references it offers at {REFERENCE_FILE.uri_template} and small copies of them at "
            f"{REFERENCE.uri_template}.",
        )

    async def _call_tool_or_explain(
        self, ctx: ServerRequestContext[Any], params: CallToolRequestParams
    ) -> CallToolResult | InputRequiredResult:
        # A low-level handler's exception is a protocol error the model never reads, so a named failure is a result.
        try:
            return await self._call_tool(ctx, params)
        except ImageDesignError as error:
            return CallToolResult(
                content=[TextContent(type="text", text=str(error))],
                structured_content={"reason": error.reason, "image": error.image},
                is_error=True,
            )

    async def _call_tool(
        self, ctx: ServerRequestContext[Any], params: CallToolRequestParams
    ) -> CallToolResult | InputRequiredResult:
        arguments = params.arguments or {}
        if params.name == OPEN_APP.name:
            return await self._open_app(ctx, params)
        entry = VIEW_TOOLS_BY_NAME.get(params.name)
        if entry is None:
            known = ", ".join(tool.name for tool in [OPEN_APP, *VIEW_TOOLS])
            raise ImageDesignError(
                f"'{params.name}' is not a tool of this server. The tools are: {known}.", "no-such-tool"
            )
        if entry.anywhere is not None:
            return await entry.anywhere(self._showing, arguments)
        assert entry.in_workspace is not None
        shown = await asyncio.to_thread(require_shown, self._showing.for_call(arguments))
        return await entry.in_workspace(self._showing, arguments, shown)

    async def _open_app(
        self, ctx: ServerRequestContext[Any], params: CallToolRequestParams
    ) -> CallToolResult | InputRequiredResult:
        arguments = params.arguments or {}
        workspace = arguments.get("workspace")
        if workspace is not None:
            await asyncio.to_thread(self._showing.switch, Path(workspace))
        name = arguments.get("name")
        shown = await asyncio.to_thread(self.show, name) if name is not None else None
        app = await asyncio.to_thread(self.open)
        embedded = client_supports_apps(ctx)
        answer = (params.input_responses or {}).get(OPEN_REQUEST)
        opened = isinstance(answer, ElicitResult) and answer.action == "accept"
        if not embedded and not self._offered and _takes_url_elicitation(ctx):
            self._offered = True
            message = "Open the Image Design app."
            elicitation_id = str(uuid.uuid4())
            # Before 2026-07-28 the server asks mid-call; from it on, the server returns the question and the client
            # retries the call with the answer.
            if not ctx.session.can_send_request:
                request = ElicitRequestURLParams(message=message, url=app.url, elicitation_id=elicitation_id)
                return InputRequiredResult(input_requests={OPEN_REQUEST: ElicitRequest(params=request)})
            try:
                response = await ctx.session.elicit_url(message, app.url, elicitation_id)
            except MCPError:
                response = None
            opened = response is not None and response.action == "accept"
        if embedded:
            where = f"The app is shown to the user inline, and at {app.url} for a browser."
        elif opened:
            where = f"The user opened the app at {app.url}."
        else:
            where = f"Give the user this URL to open the app: {app.url}"
        if self.workspace is None:
            return text_result(
                f"{where} It shows no workspace yet: the user picks one there, or call `open_app` again with "
                "`workspace`."
            )
        showing = f", with {shown} in view" if shown is not None else ""
        elsewhere = self.workspace != Path.cwd().resolve()
        commands = f' Pass `--workspace "{self.workspace}"` to commands for its images.' if elsewhere else ""
        return text_result(f"{where} It shows the images in the workspace {self.workspace}{showing}.{commands}")


def _takes_url_elicitation(ctx: ServerRequestContext[Any]) -> bool:
    capabilities = ctx.session.client_capabilities
    return (
        capabilities is not None and capabilities.elicitation is not None and capabilities.elicitation.url is not None
    )
