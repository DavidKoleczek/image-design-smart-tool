"""Create or edit an image with an image model ElevenLabs serves, on the ElevenLabs account an agent provider is signed in
to."""

from datetime import UTC, datetime
from functools import partial
import math
import os
from pathlib import Path, PurePosixPath
import sys
from typing import NamedTuple

from pydantic import BaseModel

from image_design.capabilities.elevenlabs_image import flows, service
from image_design.intelligence.interface import resolve_agent_provider
from image_design.schemas import (
    ElevenLabsImageModel,
    ImageModelChoice,
    ImageRequestImage,
    ImageRequestPreview,
    ImageRunRecord,
    ImageSetting,
    Mark,
)
from image_design.shared.images import calls, image_models, pictures
from image_design.shared.images import detach as detaching
from image_design.shared.images import marks as marking
from image_design.shared.images.requests import (
    Reference,
    claimed,
    draft_from,
    drafted,
    edited_version,
    invalid,
    previewed_source,
    source,
    validated,
    write,
    write_references,
)
from image_design.shared.images.requests import references as sent_references
from image_design.shared.images.runs import DetachedRun, ImageRun, InProcessRun
from image_design.shared.images.store import StoredImage, directories, image_name, new_run_id, resolve_workspace

# What starts a detached run, given its request on stdin. Tests swap it for a command that fakes ElevenLabs.
BACKGROUND_COMMAND = [sys.executable, "-m", "image_design.capabilities.elevenlabs_image.background"]
FRAME_MS = (20, 2000)
DEFAULT_FRAMES = 8
DEFAULT_FRAME_MS = 200
AUTO = "auto"
# The side of a square image of each resolution, which an edit's resolution is worked out from.
RESOLUTION_EDGES = {"1K": 1024, "2K": 2048, "4K": 4096, "8K": 8192}
SETTINGS: tuple[ImageSetting, ...] = ("aspect_ratio", "resolution", "quality", "background", "thinking_level")


class ElevenLabsImageRequest(BaseModel):
    """Everything `generate_elevenlabs_image` was asked, which a detached run's process starts from."""

    prompt: str
    name: str
    workspace: Path | None = None
    references: list[Path] = []
    marks: list[Mark] = []
    version: str | None = None
    frame: int | None = None
    model: str | None = None
    aspect_ratio: str | None = None
    resolution: str | None = None
    size: tuple[int, int] | None = None
    quality: str | None = None
    background: str | None = None
    thinking_level: str | None = None
    frames: int | None = None
    frame_ms: int | None = None
    new_flow: bool = False
    timeout_seconds: int = 600
    origin: str | None = None
    parent: str | None = None
    draft: bool = False


async def generate_elevenlabs_image(request: ElevenLabsImageRequest, detach: bool) -> ImageRun:
    """Start creating the image the request names, or editing it when it exists, and return its run."""
    if not detach:
        return await start(request)
    _require_arguments(request, image_models.elevenlabs_model(request.model))
    # Made absolute here, so the run's process works in the same workspace whatever directory it starts in.
    workspace = resolve_workspace(request.workspace)
    absolute = request.model_copy(
        update={"workspace": workspace, "references": [path.resolve() for path in request.references]}
    )
    root, data = directories(workspace)
    return await detaching.detach(BACKGROUND_COMMAND, absolute, root, data, DetachedRun)


def request_of(**fields: object) -> ElevenLabsImageRequest:
    return validated(ElevenLabsImageRequest, **{name: value for name, value in fields.items() if value is not None})


def preview_elevenlabs_image_request(request: ElevenLabsImageRequest) -> ImageRequestPreview:
    """What the request would send, checked the same way, with nothing sent or kept. Whether an agent provider is
    signed in to ElevenLabs is not checked."""
    model = image_models.elevenlabs_model(request.model)
    _require_arguments(request, model)
    root, data = directories(request.workspace)
    image = image_name(request.name, root, data)
    sent_references(request.references)
    edited = previewed_source(root, data, image, request.version)
    plan = _plan(request, image, edited, model)
    images = [ImageRequestImage(role="source", path=edited)] if edited is not None else []
    if request.marks:
        images.append(ImageRequestImage(role="marked-copy", path=None))
    images.extend(ImageRequestImage(role="reference", path=path) for path in request.references)
    animated = PurePosixPath(image).suffix.lower() == ".gif"
    sent = service.parameters(_call(model, plan, []), model, animated)
    return ImageRequestPreview(
        method="elevenlabs",
        name=image,
        edits=edited is not None,
        prompt=plan.prompt,
        added=plan.prompt[len(request.prompt) :].strip() or None,
        images=images,
        parameters={"model": model.id, **{name: value for name, value in sent.items() if value is not None}},
    )


async def start(request: ElevenLabsImageRequest) -> InProcessRun:
    """Check the request, keep what it sends, and start sending it."""
    root, data = directories(request.workspace)
    name = image_name(request.name, root, data)
    suffix = PurePosixPath(name).suffix.lower()
    parent = calls.parent_of(root, data, request.parent, name)
    model = image_models.elevenlabs_model(request.model or calls.given_model(parent, "elevenlabs"))
    calls.require_given(parent, ImageModelChoice(provider="elevenlabs", model=model.id), name)
    _require_arguments(request, model)
    # An agent provider carries the call. Whether one is signed in to ElevenLabs shows once it connects.
    resolve_agent_provider()
    sent = sent_references(request.references)
    run_id = new_run_id()
    holding = drafted(root, data, name, run_id) if request.draft else claimed(root, data, name, run_id)
    with holding as (image, lock):
        if request.draft:
            request = request.model_copy(update={"version": draft_from(image, request.version)})
        folder = image.run_folder(run_id)
        call = _prepare(request, sent, image, model, folder / "inputs")
        version = edited_version(image, request.version)
        run = ImageRunRecord(
            id=run_id,
            method="elevenlabs",
            prompt=request.prompt,
            request={
                "model": model.id,
                **call.settings,
                **call.model_dump(mode="json", include={"size", "frames", "frame_ms"}, exclude_none=True),
                "images": [path.relative_to(folder).as_posix() for path in call.images],
                **({"version": version} if version else {}),
            },
            origin=request.origin,
            pid=os.getpid(),
            started=datetime.now(UTC),
            draft=image.draft_file(run_id, suffix) if request.draft else None,
        )
        calls.record(run, parent, image)
        image.save_run(run)
        placed = flows.Placed(resolve_workspace(request.workspace), data, image.record.id, image.name)
        work = partial(service.send, call, model, placed, run_id, suffix, request.new_flow)
        return InProcessRun(image, run, work, request.timeout_seconds, lock, suffix)


class _Plan(NamedTuple):
    """What a request sends, worked out from what was asked and the image being edited, before anything is written."""

    edited: Path | None
    frame: int
    prompt: str
    settings: dict[str, str]
    size: tuple[int, int] | None
    frames: int | None
    frame_ms: int | None


def _plan(request: ElevenLabsImageRequest, name: str, edited: Path | None, model: ElevenLabsImageModel) -> _Plan:
    """Work out what the request sends to edit the file `edited`, or to create the image when there is none, once it
    is known the model can take it."""
    if edited is None:
        given = {"marks": bool(request.marks), "frame": request.frame is not None}
        what = next((what for what, used in given.items() if used), None)
        if what is not None:
            raise invalid(
                f"There is no image named {name} to edit, so {what} cannot be used. Leave it out to create the "
                "image, or name an image that exists.",
                name,
            )
    if len(request.references) + (edited is not None) + bool(request.marks) > model.max_images:
        raise invalid(
            f"{model.label} takes at most {model.max_images} images, counting the image being edited and, with marks, "
            "its marked copy. Send fewer references.",
            name,
        )
    marking.require_marks(request.marks)
    picture = pictures.read(edited) if edited is not None else None
    if picture is not None and request.frame is not None and not 0 <= request.frame < picture.frames:
        raise invalid(
            f"{name} has {picture.frames} frame(s), so frame {request.frame} does not exist. Pass a frame from 0 to "
            f"{picture.frames - 1}.",
            name,
        )
    settings, size = _shape(request, model, picture)
    frames, frame_ms = _length(request, model, picture)
    prompt = request.prompt
    if request.marks:
        prompt = f"{prompt}\n\n{marking.COPY_NOTE}\n{marking.describe(request.marks)}"
    return _Plan(edited, request.frame or 0, prompt, settings, size, frames, frame_ms)


def _shape(
    request: ElevenLabsImageRequest, model: ElevenLabsImageModel, picture: pictures.Picture | None
) -> tuple[dict[str, str], tuple[int, int] | None]:
    """The settings to send, and the exact size where one takes the place of the aspect ratio and resolution. An edit
    keeps the shape and about the size of the image being edited, unless the request says otherwise."""
    settings: dict[str, str] = {name: value for name in SETTINGS if (value := getattr(request, name)) is not None}
    size = request.size
    animated = _animated(request.name)
    shaped = "aspect_ratio" in settings or "resolution" in settings
    if size is None and picture is not None and model.custom_size and not shaped and not animated:
        size = pictures.nearest_size(picture.width, picture.height)
    if size is None:
        # ElevenLabs's own default is 16:9 for some models, also on an edit of an image of another shape.
        settings.setdefault("aspect_ratio", AUTO)
        if picture is not None and not animated and "resolution" in model.settings:
            settings.setdefault("resolution", _nearest_resolution(picture, model.settings["resolution"]))
    return settings, size


def _length(
    request: ElevenLabsImageRequest, model: ElevenLabsImageModel, picture: pictures.Picture | None
) -> tuple[int | None, int | None]:
    """For a .gif, how many frames it has and how long each shows. An edit keeps the image's own, as near as the model
    makes them."""
    if not _animated(request.name):
        return None, None
    moving = picture if picture is not None and picture.frames > 1 else None
    wanted = moving.frames if moving is not None else DEFAULT_FRAMES
    frames = request.frames or min(model.frames, key=lambda count: abs(count - wanted))
    frame_ms = request.frame_ms or (moving.frame_ms if moving is not None else None) or DEFAULT_FRAME_MS
    return frames, min(max(frame_ms, FRAME_MS[0]), FRAME_MS[1])


def _prepare(
    request: ElevenLabsImageRequest,
    references: list[Reference],
    image: StoredImage,
    model: ElevenLabsImageModel,
    inputs: Path,
) -> service.ImageCall:
    """The call to send, with the images it sends written into `inputs`: the image being edited, its marked copy, then
    the references."""
    plan = _plan(request, image.name, source(image, request.version), model)
    inputs.mkdir(parents=True, exist_ok=True)
    sent: list[Path] = []
    if plan.edited is not None:
        original = pictures.frame_png(plan.edited, plan.frame)
        sent.append(write(inputs / "image.png", original))
        if request.marks:
            sent.append(write(inputs / "marked.png", marking.drawn(original, request.marks)))
    sent.extend(write_references(references, inputs))
    return _call(model, plan, sent)


def _call(model: ElevenLabsImageModel, plan: _Plan, images: list[Path]) -> service.ImageCall:
    return service.ImageCall(
        model=model.id,
        prompt=plan.prompt,
        images=images,
        settings=plan.settings,
        size=plan.size,
        frames=plan.frames,
        frame_ms=plan.frame_ms,
    )


def _require_arguments(request: ElevenLabsImageRequest, model: ElevenLabsImageModel) -> None:
    """Raise for arguments the model cannot take, before anything is kept or sent."""
    name = request.name
    choice = ImageModelChoice(provider="elevenlabs", model=model.id)
    animated = _animated(name)
    if PurePosixPath(name.replace("\\", "/")).suffix.lower() not in model.formats:
        raise invalid(
            f"{model.label} makes {' and '.join(model.formats)} images through ElevenLabs, so it cannot make {name}. "
            "Name one of those, or use generate_openai_image for other formats.",
            name,
        )
    if not request.prompt.strip():
        raise invalid("The prompt is empty. Say what to make, or what to change.", name)
    if request.timeout_seconds <= 0:
        raise invalid("timeout_seconds must be more than 0.", name)
    for setting in SETTINGS:
        if (value := getattr(request, setting)) is not None:
            image_models.require_setting(choice, setting, value, name)
    if request.size is not None:
        if not model.custom_size:
            raise invalid(f"{model.label} takes no exact size. Pass aspect_ratio and resolution instead.", name)
        if animated:
            raise invalid("ElevenLabs sets the size of a .gif by its shape. Pass aspect_ratio instead of size.", name)
        if request.aspect_ratio is not None or request.resolution is not None:
            raise invalid("size takes the place of aspect_ratio and resolution. Pass one or the other.", name)
        if (problem := pictures.size_problem(*request.size, animated=False)) is not None:
            width, height = pictures.nearest_size(*request.size)
            raise invalid(
                f"The size {request.size[0]}x{request.size[1]} does not work: {problem}. The nearest size that works "
                f"is {width}x{height}.",
                name,
            )
    if not animated and (request.frames is not None or request.frame_ms is not None):
        raise invalid("frames and frame_ms are for a .gif. Leave them out, or name a .gif.", name)
    if request.frames is not None and request.frames not in model.frames:
        counts = ", ".join(str(count) for count in model.frames)
        raise invalid(f"frames is {request.frames}. {model.label} makes a .gif of {counts} frames.", name)
    if request.frame_ms is not None and not FRAME_MS[0] <= request.frame_ms <= FRAME_MS[1]:
        raise invalid(f"frame_ms is {request.frame_ms}. A frame lasts {FRAME_MS[0]} to {FRAME_MS[1]} ms.", name)


def _nearest_resolution(picture: pictures.Picture, resolutions: list[str]) -> str:
    edge = math.sqrt(picture.width * picture.height)
    return min(resolutions, key=lambda each: abs(math.log(edge / RESOLUTION_EDGES[each])))


def _animated(name: str) -> bool:
    return PurePosixPath(name.replace("\\", "/")).suffix.lower() == ".gif"
