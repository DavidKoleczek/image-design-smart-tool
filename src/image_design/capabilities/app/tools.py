"""What the app's MCP server offers to agents and MCP Apps hosts: `open_app`, the view resource, and resource templates."""

from typing import Any

from mcp.server.apps import APP_MIME_TYPE
from mcp.types import Resource, ResourceTemplate, Tool

VIEW_URI = "ui://image-design/app"
IMAGE_FILE_PREFIX = "image-design://images/"
IMAGE_VERSION_PREFIX = "image-design://versions/"
IMAGE_THUMBNAIL_PREFIX = "image-design://thumbnails/"
RUN_PREVIEW_PREFIX = "image-design://previews/"
IMAGE_FRAME_PREFIX = "image-design://frames/"
FRAME_THUMBNAIL_PREFIX = "image-design://frame-thumbnails/"
REFERENCE_PREFIX = "image-design://references/"
REFERENCE_FILE_PREFIX = "image-design://reference-files/"
# In the URI of a thumbnail or a frame, names the image's file where a version's id would be.
FILE = "file"
APP_ONLY = {"ui": {"resourceUri": VIEW_URI, "visibility": ["app"]}}
# What each view tool that works in the app's workspace takes, so a call sent as the app switched is refused rather
# than made in the other workspace.
SHOWN: dict[str, Any] = {
    "workspace": {
        "type": "string",
        "description": "The workspace the view shows, as `read_app_workspaces` returns it; a call for another fails "
        "with reason `workspace-changed`",
    }
}
OPEN_APP = Tool(
    name="open_app",
    description="Show the Image Design app, where the user sees the images in a workspace, and return its browser "
    "URL. Hosts that render MCP Apps show it inline. Opening it again returns the same URL.",
    input_schema={
        "type": "object",
        "properties": {
            "workspace": {
                "type": "string",
                "description": "The top-level directory of the user's project, whose .image-design holds the images "
                "to show, absolute or relative to where this server started. Omit it to keep the one the app shows, "
                "which the user can switch in the app.",
            },
            "name": {
                "type": "string",
                "description": "An image to bring up, by its path in .image-design. An open app switches to it.",
            },
        },
    },
    _meta={"ui": {"resourceUri": VIEW_URI}},
)
VIEW = Resource(uri=VIEW_URI, name="Image Design app", mime_type=APP_MIME_TYPE)
IMAGE_FILE = ResourceTemplate(
    name="Image file",
    uri_template=f"{IMAGE_FILE_PREFIX}{{+name}}",
    description="An image's file, as base64, for the app's view.",
)
IMAGE_VERSION = ResourceTemplate(
    name="Image version",
    uri_template=f"{IMAGE_VERSION_PREFIX}{{version}}/{{+name}}",
    description="A version kept for an image, by its id such as v2, as base64, for the app's view.",
)
IMAGE_THUMBNAIL = ResourceTemplate(
    name="Image thumbnail",
    uri_template=f"{IMAGE_THUMBNAIL_PREFIX}{{version}}/{{+name}}",
    description=f"A small WebP of a version of an image, or of its file when the version is `{FILE}`, as base64, for "
    "the app's view.",
)
RUN_PREVIEW = ResourceTemplate(
    name="Run preview",
    uri_template=f"{RUN_PREVIEW_PREFIX}{{run}}/{{index}}/{{+name}}",
    description="An in-progress image of a run on an image, by the run's id and the index its `preview` event has, as "
    "base64, for the app's view.",
)
IMAGE_FRAME = ResourceTemplate(
    name="Image frame",
    uri_template=f"{IMAGE_FRAME_PREFIX}{{version}}/{{index}}/{{+name}}",
    description=f"One frame of a version of an image, or of its file when the version is `{FILE}`, by its index from "
    "0, as a PNG in base64, for the app's view.",
)
FRAME_THUMBNAIL = ResourceTemplate(
    name="Frame thumbnail",
    uri_template=f"{FRAME_THUMBNAIL_PREFIX}{{version}}/{{index}}/{{+name}}",
    description="A small WebP of one frame, named as a frame is, as base64, for the app's view.",
)
REFERENCE = ResourceTemplate(
    name="Reference",
    uri_template=f"{REFERENCE_PREFIX}{{+path}}",
    description="A small WebP of an image the app offers as a reference, by its path on this machine: an image in "
    "the app's workspace, one that is pinned, in a folder pinned to show its files, used before, chosen in the file "
    "dialog, or kept for an image: a version, or a copy of what a run was given. As base64, for the app's view.",
)
REFERENCE_FILE = ResourceTemplate(
    name="Reference file",
    uri_template=f"{REFERENCE_FILE_PREFIX}{{+path}}",
    description="An image the app offers as a reference, by its path on this machine, as a request sends it: a PNG, "
    "JPEG, or WebP as it is, and any other image as a PNG. As base64, for the app's view to show it large.",
)
IMAGE_RESOURCES = [
    IMAGE_FILE,
    IMAGE_VERSION,
    IMAGE_THUMBNAIL,
    IMAGE_FRAME,
    FRAME_THUMBNAIL,
    RUN_PREVIEW,
    REFERENCE,
    REFERENCE_FILE,
]
