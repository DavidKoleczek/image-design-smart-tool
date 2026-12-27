"""View tools for image generation, design, SVG drawing, steering, previewing, exporting, and cancellation."""

import asyncio
from typing import Any

from mcp.types import CallToolResult, Tool

from image_design.capabilities.app.showing import ORIGIN, Showing, Shown
from image_design.capabilities.app.tools import APP_ONLY, SHOWN
from image_design.capabilities.app.view_tools.registry import (
    IMAGE_NAME,
    UPLOAD,
    ViewTool,
    WorkspaceHandler,
    structured_result,
    text_result,
)

REQUEST = {
    "prompt": {"type": "string", "description": "What to make, or what to change, sent as written"},
    "name": {
        "type": "string",
        "description": "The image's path in .image-design. A new name creates the image, and the name of one that "
        "exists edits it",
    },
    "version": {"type": "string", "description": "The version to edit, such as v2. Omit it for the image's file"},
}
REFERENCE_PATH = {"type": "string", "description": "An image file's path on this machine, as the app offered it"}
REFERENCES = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "path": REFERENCE_PATH,
            "frame": {"type": "integer", "minimum": 0, "description": "With `path`, the frame of an animation to send"},
            "upload": UPLOAD,
        },
    },
    "description": "Other images to send with the prompt, in order. Each is a `path` the app offers as a reference, "
    "with a `frame` to send one frame of an animation, or the `upload` holding a file sent with `upload_file`",
}
MARKS = {
    "type": "array",
    "items": {"type": "object"},
    "description": "Shapes drawn over the image being edited, each with a `shape`, its `points` as fractions of the "
    "image, a `color`, for a sketch of several strokes its further `strokes`, a `note` of what the person says about "
    "it, and `numbered` true to draw its number beside it",
}
OPENAI_REQUEST: dict[str, Any] = {
    "type": "object",
    "properties": {
        **REQUEST,
        "references": REFERENCES,
        "marks": MARKS,
        "mask": {
            "type": "string",
            "description": "The upload holding a PNG the image's size, transparent where the model may make changes",
        },
        "frame": {
            "type": "integer",
            "minimum": 0,
            "description": "When the image being edited is an animation, the frame to send. Omit it for the first",
        },
        "model": {"type": "string", "description": "An OpenAI image model's ID. Omit it for the default"},
        "size": {
            "type": "array",
            "items": {"type": "integer"},
            "minItems": 2,
            "maxItems": 2,
            "description": "Width and height. Omit it for the API's choice, or on an edit the image's own size",
        },
        "quality": {"type": "string"},
        "complexity": {"type": "string"},
        "background": {"type": "string"},
        "compression": {"type": "integer", "description": "0 to 100, for a .jpg or .webp"},
        "frames": {"type": "integer", "description": "For a .gif, how many frames. Omit it on an edit to keep its own"},
        "frame_ms": {
            "type": "integer",
            "description": "For a .gif, how long each frame shows. Omit it on an edit to keep its own",
        },
        "previews": {"type": "integer", "description": "In-progress images to ask for"},
        **SHOWN,
    },
    "required": ["prompt", "name"],
}
CHATGPT_REQUEST: dict[str, Any] = {
    "type": "object",
    "properties": {
        **REQUEST,
        "references": REFERENCES,
        "marks": MARKS,
        "transparent": {"type": "boolean", "description": "Ask for a transparent background"},
        "model": {"type": "string", "description": "The Codex model that carries the request. Omit it for the default"},
        "reasoning_effort": {"type": "string", "description": "That model's reasoning effort"},
        **SHOWN,
    },
    "required": ["prompt", "name"],
}
ELEVENLABS_REQUEST: dict[str, Any] = {
    "type": "object",
    "properties": {
        **REQUEST,
        "references": REFERENCES,
        "marks": MARKS,
        **{
            name: OPENAI_REQUEST["properties"][name]
            for name in ("frame", "size", "quality", "background", "frames", "frame_ms")
        },
        "model": {"type": "string", "description": "An image model ElevenLabs has. Omit it for the default"},
        "aspect_ratio": {"type": "string", "description": "Omit it for the image's own, or the model's choice"},
        "resolution": {"type": "string", "description": "Omit it for the image's own, or ElevenLabs's default"},
        "thinking_level": {"type": "string"},
        **SHOWN,
    },
    "required": ["prompt", "name"],
}
SVG_LIMIT = {"type": ["integer", "null"], "minimum": 1}
SVG_REQUEST: dict[str, Any] = {
    "type": "object",
    "properties": {
        "prompt": {"type": "string", "description": "What to draw, or what to change, sent as written"},
        "name": {
            "type": "string",
            "description": "The drawing's path in .image-design, ending in .svg. A new name draws it, and the name of "
            "one that exists changes it",
        },
        "references": REFERENCES,
        "marks": MARKS,
        "canvas": {
            "type": "array",
            "items": {"type": "integer"},
            "minItems": 2,
            "maxItems": 2,
            "description": "A new drawing's width and height. Omit it for the default, and on an edit to keep the "
            "drawing's",
        },
        "max_bytes": {**SVG_LIMIT, "description": "The most bytes the SVG file can have; null for any"},
        "resume_session": {
            "type": "boolean",
            "description": "Continue the drawing's last agent session, so the agent remembers the earlier requests",
        },
        "agent_provider": {"type": "string", "description": "`codex` or `claude`. Omit it for the default"},
        "model": {"type": "string", "description": "The agent's model. Omit it for the agent provider's default"},
        "reasoning_effort": {"type": "string", "description": "That model's reasoning effort"},
        "timeout_seconds": {**SVG_LIMIT, "description": "How long the run may take; null for no limit"},
        **SHOWN,
    },
    "required": ["prompt", "name"],
}
DESIGN_REQUEST: dict[str, Any] = {
    "type": "object",
    "properties": {
        "prompt": {"type": "string", "description": "What the person asks of the agent, not what an image model gets"},
        "name": REQUEST["name"],
        "references": REFERENCES,
        "marks": MARKS,
        "mask": {
            "type": "string",
            "description": "The upload holding a PNG the image's size, transparent where changes may go",
        },
        "version": {"type": "string", "description": "The version the request is about. Omit it for the file"},
        "frame": {"type": "integer", "minimum": 0, "description": "For an animation, the frame it is about"},
        "resume_session": {
            "type": "boolean",
            "description": "Continue the image's agent's last session, so it remembers the conversation",
        },
        "image_provider": {
            "type": "string",
            "description": "Where the agent makes its images: `openai`, `chatgpt`, or `elevenlabs`. Omit it for the "
            "default",
        },
        "image_model": {"type": "string", "description": "The image model it makes them with. Omit it for the default"},
        "size": {
            **OPENAI_REQUEST["properties"]["size"],
            "description": "Width and height the agent passes to its calls. Omit it for the agent's choice",
        },
        "quality": {"type": "string", "description": "The quality the agent passes to its calls"},
        "complexity": {"type": "string", "description": "The complexity the agent passes to its calls"},
        "background": {"type": "string", "description": "The background the agent passes to its calls"},
        "aspect_ratio": {"type": "string", "description": "The aspect ratio the agent passes to its calls"},
        "resolution": {"type": "string", "description": "The resolution the agent passes to its calls"},
        "thinking_level": {"type": "string", "description": "The thinking level the agent passes to its calls"},
        "agent_provider": {"type": "string", "description": "`codex` or `claude`. Omit it for the default"},
        "model": {"type": "string", "description": "The agent's model. Omit it for the agent provider's default"},
        "reasoning_effort": {"type": "string", "description": "That model's reasoning effort"},
        "timeout_seconds": {**SVG_LIMIT, "description": "How long the agent may work; null for no limit"},
        **SHOWN,
    },
    "required": ["prompt", "name"],
}


async def _list_methods(showing: Showing, arguments: dict[str, Any]) -> CallToolResult:
    methods = await asyncio.to_thread(showing.generation.list_image_methods)
    return structured_result(methods.model_dump(mode="json"))


def _generate_handler(tool: Tool) -> WorkspaceHandler:
    async def handle(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
        # In a process of its own, so the image goes on being made when the app or its host closes.
        request = await asyncio.to_thread(showing.build_request, arguments, tool, shown)
        run = await showing.generate[tool.name](**request, origin=ORIGIN, detach=True)
        references = await asyncio.to_thread(showing.took_references, arguments, run, shown)
        started = {"name": run.name, "run_id": run.run_id, "references": [str(path) for path in references]}
        return structured_result(started)

    return handle


def _preview_handler(tool: Tool) -> WorkspaceHandler:
    async def handle(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
        preview = showing.preview[tool.name]
        previewed = await asyncio.to_thread(lambda: preview(**showing.build_request(arguments, tool, shown)))
        return structured_result(previewed.model_dump(mode="json"))

    return handle


def _steer_handler(tool: Tool) -> WorkspaceHandler:
    async def handle(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
        steer = showing.steer[tool.name]
        request = await asyncio.to_thread(showing.build_request, arguments, tool, shown)
        await asyncio.to_thread(lambda: steer(**request, origin=ORIGIN))
        await asyncio.to_thread(showing.clear_taken, arguments)
        return text_result(f"Left the message for the agent working on {arguments['name']}.")

    return handle


async def _export_svg(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    return structured_result({"path": await showing.export_svg(arguments, shown)})


async def _cancel_image(showing: Showing, arguments: dict[str, Any], shown: Shown) -> CallToolResult:
    await asyncio.to_thread(showing.images.cancel_image, arguments["name"], shown.workspace)
    return text_result(f"Asked the run on {arguments['name']} to stop.")


def _make_generate(name: str, description: str, schema: dict[str, Any]) -> ViewTool:
    tool = Tool(name=name, description=description, input_schema=schema, _meta=APP_ONLY)
    return ViewTool(tool, in_workspace=_generate_handler(tool))


def _make_preview(name: str, description: str, schema: dict[str, Any]) -> ViewTool:
    tool = Tool(name=name, description=description, input_schema=schema, _meta=APP_ONLY)
    return ViewTool(tool, in_workspace=_preview_handler(tool))


def _make_steer(name: str, description: str, message_description: str) -> ViewTool:
    tool = Tool(
        name=name,
        description=description,
        input_schema={
            "type": "object",
            "properties": {
                "name": IMAGE_NAME,
                "message": {"type": "string", "description": message_description},
                "references": REFERENCES,
                "marks": MARKS,
                **SHOWN,
            },
            "required": ["name", "message"],
        },
        _meta=APP_ONLY,
    )
    return ViewTool(tool, in_workspace=_steer_handler(tool))


TOOLS: list[ViewTool] = [
    ViewTool(
        Tool(
            name="list_image_methods",
            description="The ways of making an image, whether each is set up on this machine, and the models and "
            "options each takes. Called by the view.",
            input_schema={"type": "object", "properties": {}},
            _meta=APP_ONLY,
        ),
        anywhere=_list_methods,
    ),
    _make_generate(
        "generate_openai_image",
        "Start creating or editing an image in the app's workspace with an OpenAI image model, in a process of its "
        "own, and return the image's name and the run's id. Called by the view.",
        OPENAI_REQUEST,
    ),
    _make_generate(
        "generate_chatgpt_image",
        "Start creating or editing an image in the app's workspace with the image generation built into Codex, in a "
        "process of its own, and return the image's name and the run's id. Called by the view.",
        CHATGPT_REQUEST,
    ),
    _make_generate(
        "generate_elevenlabs_image",
        "Start creating or editing an image in the app's workspace with an image model ElevenLabs serves, in a process "
        "of its own, and return the image's name and the run's id. Called by the view.",
        ELEVENLABS_REQUEST,
    ),
    _make_preview(
        "preview_openai_image_request",
        "What `generate_openai_image` would send for the same arguments: the prompt, the images in order, and the "
        "parameters. Nothing is sent or kept. Called by the view.",
        OPENAI_REQUEST,
    ),
    _make_preview(
        "preview_chatgpt_image_request",
        "What `generate_chatgpt_image` would send for the same arguments: the prompt, the images in order, and the "
        "parameters. Nothing is sent or kept. Called by the view.",
        CHATGPT_REQUEST,
    ),
    _make_preview(
        "preview_elevenlabs_image_request",
        "What `generate_elevenlabs_image` would send for the same arguments: the prompt, the images in order, and the "
        "parameters. Nothing is sent or kept. Called by the view.",
        ELEVENLABS_REQUEST,
    ),
    _make_generate(
        "draw_svg_image",
        "Start drawing or changing an SVG in the app's workspace with an agent that draws it in code, in a process of "
        "its own, and return the drawing's name and the run's id. Called by the view.",
        SVG_REQUEST,
    ),
    _make_steer(
        "steer_svg_image",
        "Send a message to the agent drawing an SVG in the app's workspace while it works, with references and marks "
        "on its latest render. Called by the view.",
        "What the agent should change, sent as written",
    ),
    _make_generate(
        "design_image",
        "Start the image's agent on a request in the app's workspace, in a process of its own: it writes the image "
        "calls and makes them. Returns the image's name and the run's id. Called by the view.",
        DESIGN_REQUEST,
    ),
    _make_steer(
        "steer_image",
        "Send a message to the agent working on an image in the app's workspace while it works, with references and "
        "marks on the image. Called by the view.",
        "What the agent should do, sent as written",
    ),
    ViewTool(
        Tool(
            name="export_svg_image",
            description="Ask the person where to save a render of an SVG in their platform's save dialog, and render "
            "it there. Returns the file written, or none when they cancel. Called by the view.",
            input_schema={
                "type": "object",
                "properties": {
                    "name": IMAGE_NAME,
                    "version": {
                        "type": "string",
                        "description": "The version to render, such as v2. Omit it for the file",
                    },
                    "format": {"type": "string", "description": "The extension to render to: .png, .jpg, or .webp"},
                    "scale": {"type": "number", "exclusiveMinimum": 0, "description": "Times the drawing's size"},
                    **SHOWN,
                },
                "required": ["name", "format"],
            },
            _meta=APP_ONLY,
        ),
        in_workspace=_export_svg,
    ),
    ViewTool(
        Tool(
            name="cancel_image",
            description="Stop the run working on an image, whichever process started it. Called by the view.",
            input_schema={"type": "object", "properties": {"name": IMAGE_NAME, **SHOWN}, "required": ["name"]},
            _meta=APP_ONLY,
        ),
        in_workspace=_cancel_image,
    ),
]
