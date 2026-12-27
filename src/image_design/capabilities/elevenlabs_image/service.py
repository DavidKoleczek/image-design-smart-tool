"""Sending an image call to ElevenLabs through its MCP server: the images it sends, its node on the workspace's flow, the
wait for the image, and the download. No agent runs."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
import urllib.error
import urllib.request

from pydantic import BaseModel, Field

from image_design.capabilities.elevenlabs_image import flows
from image_design.core.skill import DISTRIBUTION
from image_design.intelligence.interface import McpCall
from image_design.intelligence.schemas import IMAGE_MEDIA_TYPES
from image_design.schemas import ElevenLabsCredits, ElevenLabsImageModel, ImageDesignError, ImageUsage
from image_design.shared.elevenlabs import connection
from image_design.shared.images import pictures
from image_design.shared.images.runs import RunOutput

# How long to leave between asking how the image is doing, when ElevenLabs does not say.
POLL_SECONDS = 3.0
# How often to ask again whether an uploaded image is ready, which it nearly always is at once.
READY_ATTEMPTS = 20
READY_SECONDS = 0.5
TRANSFER_SECONDS = 120
FAILED_STATUSES = ("failed", "error", "errored", "cancelled", "canceled")


class ImageCall(BaseModel):
    """What a call sends, by the names the tool gives it."""

    model: str
    prompt: str
    images: list[Path] = Field(description="In the order they are sent")
    settings: dict[str, str]
    size: tuple[int, int] | None = Field(default=None, description="In place of an aspect ratio and a resolution")
    frames: int | None = Field(default=None, description="For a .gif")
    frame_ms: int | None = Field(default=None, description="For a .gif")


def parameters(call: ImageCall, model: ElevenLabsImageModel, animated: bool) -> dict[str, Any]:
    """The call's settings by the names ElevenLabs gives them."""
    sent: dict[str, Any] = dict(call.settings)
    if model.custom_size:
        # Both are sent even without a size, since a node otherwise keeps the one it had.
        sent["custom_width"], sent["custom_height"] = call.size or (None, None)
    if model.frames:
        sent["output_format"] = "gif" if animated else "png"
    if animated:
        sent |= {"frame_count": call.frames, "frame_duration_ms": call.frame_ms}
        sent = {name: value for name, value in sent.items() if value is not None or name.startswith("custom_")}
    return sent


async def send(
    call: ImageCall,
    model: ElevenLabsImageModel,
    placed: flows.Placed,
    run_id: str,
    suffix: str,
    new_flow: bool,
    output: RunOutput,
) -> None:
    """Make the image, reporting its node once it is being made, and keep it."""
    async with connection() as elevenlabs:
        credits, assets = await asyncio.gather(
            _credits(elevenlabs),
            asyncio.gather(*(_uploaded(elevenlabs, path, placed.label) for path in call.images)),
        )
        made_from = flows.NodeCall(call.model, call.prompt, parameters(call, model, suffix == ".gif"), list(assets))
        async with flows.held(placed.data, run_id):
            if credits is not None:
                flows.counted(placed.data, credits)
            node = await flows.prepare(elevenlabs, placed, made_from, new_flow)
            running = {"flow_id": node.flow_id, "node_ids": [node.node_id], "generations_count": 1}
            started = await elevenlabs("creative_run_flow_nodes", running)
        session, generation = _generation(started)
        url = flows.node_url(node)
        data = {"node_url": url, "flow_id": node.flow_id, "node_id": node.node_id, "generation_id": generation}
        output.event("sent", f"ElevenLabs is making {placed.label}: {url}", data)
        link, usage = await _finished(elevenlabs, node, session, generation, _seconds(started))
    output.used(usage)
    try:
        content = await asyncio.to_thread(_downloaded, link)
    except OSError as error:
        raise ImageDesignError(
            f"The image was made and could not be downloaded: {error}. It is on its node in ElevenLabs: {url}",
            "download-failed",
        ) from None
    output.image(_kept(content, suffix, url))


async def _credits(elevenlabs: McpCall) -> ElevenLabsCredits | None:
    """The account's credits, which ElevenLabs counts as characters. None when it does not say, which does not keep the
    image from being made."""
    try:
        answer = await elevenlabs("account_get_usage", {})
    except ImageDesignError:
        return None
    used, limit, resets = (
        answer.get(key) for key in ("character_count", "character_limit", "next_character_count_reset_unix")
    )
    if not isinstance(used, int) or not isinstance(limit, int):
        return None
    return ElevenLabsCredits(
        used=used,
        limit=limit,
        resets=datetime.fromtimestamp(resets, UTC) if isinstance(resets, int) else None,
        read=datetime.now(UTC),
    )


async def _uploaded(elevenlabs: McpCall, path: Path, label: str) -> str:
    """Upload an image the call sends, and return the id ElevenLabs gives it."""
    content = await asyncio.to_thread(path.read_bytes)
    media_type = IMAGE_MEDIA_TYPES[path.suffix]
    asked = {"name": f"{label} {path.stem}", "mime_type": media_type, "file_size": len(content)}
    upload = await elevenlabs("creative_create_asset_upload", asked)
    asset = flows.text(upload, "asset_id")
    try:
        await asyncio.to_thread(_put, flows.text(upload, "upload_url"), content, media_type)
    except OSError as error:
        raise ImageDesignError(
            f"{path.name} could not be uploaded to ElevenLabs: {error}. Check the connection and try again.",
            "upload-failed",
        ) from None
    for _ in range(READY_ATTEMPTS):
        finalized = await elevenlabs("creative_finalize_asset_upload", {"asset_id": asset})
        if finalized.get("status") != "processing":
            return asset
        await asyncio.sleep(READY_SECONDS)
    raise ImageDesignError(f"ElevenLabs is still processing {path.name}. Try again in a minute.", "upload-failed")


def _generation(started: dict[str, Any]) -> tuple[str, str]:
    """The session and the image that `creative_run_flow_nodes` started; raises with why when it started none."""
    results = started.get("results") or [{}]
    result = results[0]
    session, costs = result.get("session_id"), result.get("credit_costs")
    if result.get("success") is False or not isinstance(session, str) or not isinstance(costs, dict) or not costs:
        why = result.get("error") or result.get("message") or "it gave no reason."
        raise ImageDesignError(f"ElevenLabs did not start the image: {why}", "generation-failed")
    return session, str(next(iter(costs)))


async def _finished(
    elevenlabs: McpCall, node: flows.ImageNode, session: str, generation: str, wait: float
) -> tuple[list[str], ImageUsage]:
    """Wait for the image, and return where it downloads from and what it cost."""
    asked = {"flow_id": node.flow_id, "session_ids": [session]}
    while True:
        await asyncio.sleep(wait)
        answer = await elevenlabs("creative_get_flow_run_status", asked)
        made = next((each for each in answer.get("generations") or [] if each.get("id") == generation), {})
        status = str(made.get("status") or "").lower()
        if status in FAILED_STATUSES:
            raise ImageDesignError(
                f"ElevenLabs could not make the image: {_why(answer, made)} Its node: {flows.node_url(node)}",
                "generation-failed",
            )
        if status == "completed":
            links = next(
                (each for each in answer.get("generation_links") or [] if each.get("generation_id") == generation), {}
            )
            found = [links.get("download_url"), links.get("fallback_download_url")]
            price = made.get("price") or {}
            cents = price.get("price_cents")
            usage = ImageUsage(credits=price.get("credits"), cost=None if cents is None else round(cents / 100, 6))
            return [link for link in found if isinstance(link, str)], usage
        wait = _seconds(answer)


def _why(answer: dict[str, Any], made: dict[str, Any]) -> str:
    """Why ElevenLabs says the image failed, in its own words."""
    for each in [made, *(answer.get("failures") or [])]:
        if isinstance(each, str):
            return each
        for key in ("error", "message", "reason", "failure_reason"):
            if isinstance(each.get(key), str):
                return each[key]
    return "it gave no reason."


def _seconds(answer: dict[str, Any]) -> float:
    seconds = answer.get("poll_after_seconds")
    return float(seconds) if isinstance(seconds, int | float) else POLL_SECONDS


def _put(url: str, content: bytes, media_type: str) -> None:
    headers = {"Content-Type": media_type, "User-Agent": DISTRIBUTION}
    request = urllib.request.Request(url, data=content, headers=headers, method="PUT")
    with urllib.request.urlopen(request, timeout=TRANSFER_SECONDS):
        pass


def _downloaded(links: list[str]) -> bytes:
    """What the first of the links that answers gives."""
    failure: OSError = urllib.error.URLError("ElevenLabs gave no link to it")
    for link in links:
        request = urllib.request.Request(link, headers={"User-Agent": DISTRIBUTION})
        try:
            with urllib.request.urlopen(request, timeout=TRANSFER_SECONDS) as response:
                return response.read()
        except OSError as error:
            failure = error
    raise failure


def _kept(content: bytes, suffix: str, url: str) -> bytes:
    """The image as its name says it is, a PNG or a GIF, once it is known to be an image."""
    picture = pictures.describe(content)
    if picture is None or (suffix == ".gif" and picture.format != "GIF"):
        raise ImageDesignError(
            f"What ElevenLabs made is not a {suffix} image, so it was not saved. It is on its node: {url}", "no-image"
        )
    return content if suffix == ".gif" or picture.format == "PNG" else pictures.Reel(content).png(0)
