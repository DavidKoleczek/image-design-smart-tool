"""The ElevenLabs flows a workspace's images are made on: which there are, kept in flows.json, where the last one is the
one images are made on now, and a node on it for each image, fed by a node for each image its call sends. The account's
credits, as last read, are kept with them."""

import asyncio
from collections.abc import AsyncGenerator
import contextlib
from datetime import UTC, datetime
from pathlib import Path
import time
from typing import Any, NamedTuple

from pydantic import BaseModel, Field

from image_design.intelligence.interface import McpCall
from image_design.schemas import ElevenLabsCredits, ElevenLabsFlow, ImageDesignError
from image_design.shared.images.store import (
    make_data_directory,
    read_atomically,
    release_lock,
    take_lock,
    write_atomically,
)

FLOWS = "elevenlabs/flows.json"
FLOW_URL = "https://elevenlabs.io/app/flows/{flow_id}"
NODE_URL = FLOW_URL + "?node={node_id}"
# A flow is named after its workspace's folder, so the person finds it among their flows in ElevenLabs.
NAME = "{workspace} (Image Design)"
# Held from finding an image's node until it runs, so calls made at once share a flow and no call runs with what another
# set on the node. Each holds it a few seconds.
CANVAS = "elevenlabs-flow"
CANVAS_SECONDS = 120
CANVAS_POLL_SECONDS = 0.1
IMAGES_PORT = "images"


class ImageNode(BaseModel):
    """The node an image is made on, and the nodes the tool fed it with, in order."""

    flow_id: str
    node_id: str
    sources: list[str] = Field(default_factory=list)


class Flows(BaseModel):
    """flows.json: every flow made for the workspace, oldest first, the node of each image, by the image's id, and the
    account's credits before the last image."""

    flows: list[ElevenLabsFlow] = Field(default_factory=list)
    nodes: dict[str, ImageNode] = Field(default_factory=dict)
    credits: ElevenLabsCredits | None = None


class Placed(NamedTuple):
    """An image and the workspace whose flow it is made on."""

    workspace: Path
    data: Path
    image_id: str
    label: str


class NodeCall(NamedTuple):
    """What a node makes an image from: the image model, its prompt and parameters, and the uploaded images it sends."""

    model: str
    prompt: str
    parameters: dict[str, Any]
    assets: list[str]


@contextlib.asynccontextmanager
async def held(data: Path, holder: str) -> AsyncGenerator[None]:
    """Hold the workspace's flow while the block runs, waiting for a call that holds it."""
    deadline = time.monotonic() + CANVAS_SECONDS
    while True:
        try:
            lock = take_lock(data, CANVAS, holder)
            break
        except ImageDesignError as error:
            if error.reason != "already-running":
                raise
            if time.monotonic() > deadline:
                raise ImageDesignError(
                    f"Other calls have been using the workspace's ElevenLabs flow for over {CANVAS_SECONDS} seconds. "
                    "Try again once they are done."
                ) from None
        await asyncio.sleep(CANVAS_POLL_SECONDS)
    try:
        yield
    finally:
        release_lock(lock, holder)


async def prepare(elevenlabs: McpCall, placed: Placed, call: NodeCall, new_flow: bool) -> ImageNode:
    """Set the image's node up for the call, on the flow the workspace's images are made on, and return it. The flow is
    made when there is none yet, when ElevenLabs no longer has it, or when `new_flow`."""
    known = kept(placed.data)
    flow = None if new_flow or not known.flows else known.flows[-1]
    if flow is not None:
        try:
            return await _on(elevenlabs, flow, placed, call)
        except ImageDesignError as error:
            if f"Flow '{flow.id}' was not found" not in str(error):
                raise
    name = NAME.format(workspace=placed.workspace.name)
    if known.flows:
        name = f"{name} {len(known.flows) + 1}"
    flow_id = text(await elevenlabs("creative_create_flow", {"name": name}), "flow_id")
    flow = ElevenLabsFlow(id=flow_id, name=name, url=FLOW_URL.format(flow_id=flow_id), created=datetime.now(UTC))
    known.flows.append(flow)
    _save(placed.data, known)
    return await _on(elevenlabs, flow, placed, call)


def counted(data: Path, credits: ElevenLabsCredits) -> None:
    """Keep the account's credits as they were just read. Only the call that holds the workspace's flow does."""
    flows = kept(data)
    flows.credits = credits
    _save(data, flows)


def node_url(node: ImageNode) -> str:
    return NODE_URL.format(flow_id=node.flow_id, node_id=node.node_id)


def text(answer: dict[str, Any], key: str) -> str:
    """The text ElevenLabs answered under `key`, the first when it is a list."""
    value = answer.get(key)
    if isinstance(value, list) and value:
        value = value[0]
    if not isinstance(value, str):
        raise ImageDesignError(
            f"ElevenLabs answered without {key}, so its MCP server has changed. Update image-design.", "mcp-call-failed"
        )
    return value


async def _on(elevenlabs: McpCall, flow: ElevenLabsFlow, placed: Placed, call: NodeCall) -> ImageNode:
    node = kept(placed.data).nodes.get(placed.image_id)
    if node is not None and node.flow_id == flow.id:
        try:
            fed = await elevenlabs("creative_get_flow_node", {"flow_id": flow.id, "node_id": node.node_id})
        except ImageDesignError as error:
            # The person can delete it in ElevenLabs.
            if f"Node '{node.node_id}' not found" not in str(error):
                raise
        else:
            return _keep(placed, await _changed(elevenlabs, node, _connected(fed), placed.label, call))
    return _keep(placed, await _added(elevenlabs, flow, placed.label, call))


async def _added(elevenlabs: McpCall, flow: ElevenLabsFlow, label: str, call: NodeCall) -> ImageNode:
    """Add a node for the call, fed by a node for each image it sends, which ElevenLabs lays out beside it."""
    sources = [await _source(elevenlabs, flow.id, asset) for asset in call.assets]
    added = await elevenlabs(
        "creative_add_flow_node",
        {
            "flow_id": flow.id,
            "node_type": "image-generation",
            "model_id": call.model,
            "prompt": call.prompt,
            "label": label,
            "model_parameters": call.parameters,
            **({"connect_from": sources} if sources else {}),
        },
    )
    return ImageNode(flow_id=flow.id, node_id=text(added, "node_ids"), sources=sources)


async def _changed(elevenlabs: McpCall, node: ImageNode, fed: list[str], label: str, call: NodeCall) -> ImageNode:
    """Make the image's node one for the call. It keeps the images it made, and each node that feeds it stays in place
    and is given what the call sends now, so what the person arranged stays arranged."""
    flow_id = node.flow_id
    ours = [each for each in fed if each in node.sources]
    if others := [each for each in fed if each not in node.sources]:
        edges = [{"source_node_id": each, "target_node_id": node.node_id} for each in others]
        await elevenlabs("creative_disconnect_flow_nodes", {"flow_id": flow_id, "edges": edges})
    reused, spare = ours[: len(call.assets)], ours[len(call.assets) :]
    if spare:
        await elevenlabs("creative_delete_flow_nodes", {"flow_id": flow_id, "node_ids": spare})
    await elevenlabs(
        "creative_update_node",
        {
            "flow_id": flow_id,
            "node_id": node.node_id,
            "label": label,
            "prompt": call.prompt,
            "model_id": call.model,
            # ElevenLabs puts these in place of all the node has, so one left out goes back to its default.
            "model_parameters": call.parameters,
        },
    )
    for source, asset in zip(reused, call.assets, strict=False):
        swap = {"flow_id": flow_id, "node_id": source, "content_asset_id": asset}
        await elevenlabs("creative_update_node", swap)
    more = [await _source(elevenlabs, flow_id, asset) for asset in call.assets[len(reused) :]]
    if more:
        edges = [{"source_node_id": each, "target_node_id": node.node_id, "target_port": IMAGES_PORT} for each in more]
        await elevenlabs("creative_connect_flow_nodes", {"flow_id": flow_id, "edges": edges})
    return node.model_copy(update={"sources": [*reused, *more]})


async def _source(elevenlabs: McpCall, flow_id: str, asset: str) -> str:
    arguments = {"flow_id": flow_id, "modality": "image", "content_asset_id": asset}
    return text(await elevenlabs("creative_add_flow_asset_node", arguments), "node_ids")


def _connected(node: dict[str, Any]) -> list[str]:
    """The nodes that feed the images of a node, in the order it sends them."""
    for port in node.get("input_ports") or []:
        if port.get("key") == IMAGES_PORT:
            return [str(each.get("id")) for each in port.get("connected_to") or []]
    return []


def _keep(placed: Placed, node: ImageNode) -> ImageNode:
    known = kept(placed.data)
    known.nodes[placed.image_id] = node
    _save(placed.data, known)
    return node


def kept(data: Path) -> Flows:
    """What flows.json holds, nothing yet when it cannot be read."""
    try:
        return Flows.model_validate_json(read_atomically(data / FLOWS))
    except (OSError, ValueError):
        return Flows()


def _save(data: Path, flows: Flows) -> None:
    """Keep the flows. Only the call that holds the workspace's flow writes them."""
    make_data_directory(data)
    path = data / FLOWS
    path.parent.mkdir(exist_ok=True)
    write_atomically(path, flows.model_dump_json(indent=2))
