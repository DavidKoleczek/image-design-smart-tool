"""Schemas for images, marks, versions, runs, events, listings, imports, relinking, previews, frames, and SVGs."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

from image_design.schema_models.core import AgentProvider

# The folder in a workspace, the top-level directory of the user's project, that holds the images and the tool's data.
IMAGES_FOLDER = ".image-design"
ImageFormat = Literal["png", "jpeg", "webp", "gif"]
# The extensions a raster image's name can end in, and the format each is saved in.
IMAGE_FORMATS: dict[str, ImageFormat] = {".png": "png", ".jpg": "jpeg", ".webp": "webp", ".gif": "gif"}
# The extension of an SVG image's name, the other kind of image the tool keeps.
SVG_SUFFIX = ".svg"
# Who serves the image models, each through a command of its own. Also the order one is picked in when none is named.
ImageProvider = Literal["openai", "chatgpt", "elevenlabs"]
IMAGE_PROVIDERS: tuple[ImageProvider, ...] = get_args(ImageProvider)
ImageMethod = Literal["openai", "chatgpt", "elevenlabs", "svg", "imported", "design"]
ImageRunStatus = Literal["running", "done", "failed", "cancelled", "timed-out"]
ImageEventKind = Literal["started", "sent", "preview", "agent", "steered", "version", "draft", "finished", "failed"]
MarkShape = Literal["circle", "box", "arrow", "sketch"]
Fraction = Annotated[float, Field(ge=0, le=1)]
DEFAULT_SVG_CANVAS = (512, 512)
ImageRequestRole = Literal["source", "marked-copy", "reference", "marks", "mask"]


class ImageModelChoice(BaseModel):
    """An image model at the image provider that serves it. A model has the same ID at every provider that has it."""

    model_config = ConfigDict(frozen=True)

    provider: ImageProvider
    model: str | None = Field(default=None, description="None for ChatGPT, which chooses its own")

    @model_validator(mode="before")
    @classmethod
    def _from_text(cls, value: Any) -> Any:
        """Take `provider/model`, as a command line gives it. A model's ID alone is at OpenAI, which is what a config
        kept before there was another provider means by it."""
        if not isinstance(value, str):
            return value
        provider, _, model = value.partition("/")
        if provider in IMAGE_PROVIDERS:
            return {"provider": provider, "model": model or None}
        return {"provider": "openai", "model": value}

    def __str__(self) -> str:
        return f"{self.provider}/{self.model}" if self.model else self.provider


class ElevenLabsFlow(BaseModel):
    """A flow in ElevenLabs that a workspace's images are made on."""

    id: str
    name: str
    url: str
    created: datetime


class ElevenLabsCredits(BaseModel):
    """An ElevenLabs account's credits, as they were last read, which is before each image is made."""

    used: int
    limit: int
    resets: datetime | None = Field(default=None, description="When `used` next starts over")
    read: datetime = Field(description="When they were read; ElevenLabs's own count runs minutes behind")


class Mark(BaseModel):
    """A shape drawn over an image to show what a request refers to."""

    shape: MarkShape
    points: list[tuple[Fraction, Fraction]] = Field(
        min_length=2,
        description="Fractions of the image's width and height from its top left: two opposite corners for a circle "
        "or a box, the tail and then the head for an arrow, and each point along a sketch",
    )
    strokes: list[list[tuple[Fraction, Fraction]]] = Field(
        default_factory=list,
        description="For a sketch drawn in several strokes, each stroke after the first, which `points` is",
    )
    color: str = Field(default="red", description="A CSS color name or a hex code")
    note: str = Field(default="", description="What it points at, or what the person asks for there")
    numbered: bool = Field(
        default=False,
        description="Whether its number, its place among the marks from 1, is drawn beside it, so a prompt can name "
        "it by number",
    )


class ImageUsage(BaseModel):
    """What a run used: the tokens the service reported, and what they cost."""

    input_text_tokens: int = 0
    input_image_tokens: int = 0
    output_tokens: int = 0
    credits: float | None = Field(default=None, description="For ElevenLabs, the credits the image was priced at")
    cost: float | None = Field(default=None, description="US dollars at the model's published prices; None if unknown")


class ImageVersion(BaseModel):
    """One version of an image: a file kept with the image's data, and what made it."""

    id: str = Field(description="v1, v2, and so on, in the order they were made")
    file: Path = Field(description="Relative to the image's folder in the data directory as kept, absolute in results")
    width: int
    height: int
    frames: int = Field(default=1, description="More than 1 for an animation")
    sha256: str
    method: ImageMethod = Field(
        description="What made it; `imported` for a file the tool found in place or was given to bring in"
    )
    run_id: str | None = None
    created: datetime
    script: Path | None = Field(
        default=None,
        description="For an SVG the tool drew, the image.py that builds it, kept as `file` is, with its lock beside it "
        "under the same name and .lock added",
    )
    drafts: list[str] = Field(
        default_factory=list,
        description="For a file kept with `add_image_version` that was made from drafts, such as a merge of them, the "
        "drafts by their run ids",
    )


class ImageVersions(BaseModel):
    """versions.json: every version of an image, and which one its file holds."""

    current: str | None = Field(default=None, description="The version in the image's file")
    versions: list[ImageVersion] = Field(default_factory=list)


class SvgBudgets(BaseModel):
    """What an SVG drawing should stay within. The agent is told them, and `check_svg_image` measures against them."""

    canvas: tuple[int, int] = Field(description="Width and height, the size of the SVG's view")
    max_bytes: int | None = Field(default=None, description="The size of the SVG file; None for any")


class ImageRecord(BaseModel):
    """image.json: what marks an image as one the tool keeps data for. It is committed with the project."""

    tool: Literal["image-design"] = "image-design"
    id: str = Field(description="Names the image's folder in the data directory, and stays the same when it moves")
    name: str = Field(description="The image's path in its directory, with forward slashes")
    created: datetime
    budgets: SvgBudgets | None = Field(
        default=None, description="For an SVG the tool drew, the budgets of its last drawing, which an edit keeps"
    )


class ImageRunRecord(BaseModel):
    """One request on an image, as runs.json keeps it while it runs and after."""

    id: str
    method: ImageMethod
    prompt: str
    request: dict[str, Any] = Field(
        description="The settings it was sent with, and the files it sent, as copied into the run's folder"
    )
    origin: str | None = Field(default=None, description="Who asked, such as `app`")
    agent_provider: AgentProvider | None = Field(default=None, description="For an agentic method, what ran the agent")
    session_id: str | None = Field(
        default=None, description="For an agentic method, the agent's session, which a later run can resume"
    )
    status: ImageRunStatus = "running"
    pid: int = Field(description="The process running it; a `running` run whose process is gone has crashed")
    started: datetime
    last_event: datetime | None = None
    finished: datetime | None = None
    versions: list[str] = Field(
        default_factory=list, description="The versions it made, and for a draft the one it was kept as"
    )
    draft: Path | None = Field(
        default=None,
        description="For a draft, which keeps its image apart rather than as a version, the file it keeps it in, "
        "relative to the image's folder in the data directory; None for a call that makes versions",
    )
    image_prompt: str | None = Field(
        default=None, description="The prompt the image model received, when the method words it rather than the caller"
    )
    usage: ImageUsage | None = None
    error: str | None = None
    parent: str | None = Field(
        default=None, description="For an image call an agent made with `design_image`, the run of that agent"
    )
    parent_image: str | None = Field(
        default=None, description="The id of the image that agent's run is kept with, which may be another image"
    )


class ImageRuns(BaseModel):
    """runs.json: every request on an image. Not committed, since it changes with every event and names processes."""

    runs: list[ImageRunRecord] = Field(default_factory=list)


class ImageEvent(BaseModel):
    """One line of a run's events.jsonl."""

    time: datetime = Field(default_factory=lambda: datetime.now(UTC))
    run_id: str
    kind: ImageEventKind
    text: str = Field(default="", description="What happened, for a person to read")
    data: dict[str, Any] = Field(default_factory=dict)


class ImageResult(BaseModel):
    """How a run ended, and what it made."""

    name: str
    path: Path = Field(description="The image's file")
    directory: Path
    data_directory: Path
    run_id: str
    status: ImageRunStatus
    versions: list[ImageVersion] = Field(
        default_factory=list, description="The versions it made; the first went into the image's file"
    )
    draft: Path | None = Field(default=None, description="For a draft, the file its image is in, once it made one")
    usage: ImageUsage | None = None
    error: str | None = None


class ImageDesignStatus(BaseModel):
    """How the last run of an image's agent is going."""

    run_id: str
    status: ImageRunStatus
    started: datetime
    session_id: str | None = Field(default=None, description="Its agent's session, which a later run can resume")
    agent_provider: AgentProvider | None = None


class ImageSummary(BaseModel):
    """An image, its versions, and how its last run went."""

    name: str
    id: str | None = Field(
        description="Names what the tool keeps for the image, and stays the same when it moves; None for a file the "
        "tool keeps nothing for"
    )
    path: Path
    width: int | None = Field(description="Of the image's file; None when it has no file, or one that cannot be read")
    height: int | None
    frames: int | None = Field(description="More than 1 for an animation")
    modified: datetime | None = Field(description="When the image's file was last written; None when it has no file")
    sha256: str | None = Field(description="Of the image's file, which changes when its content does")
    current: str | None = Field(
        description="The version in the image's file; None when the file has been changed by hand since"
    )
    versions: list[ImageVersion] = Field(description="Empty for a file the tool has made no change to yet")
    status: ImageRunStatus | None = Field(
        description="Its last run's status, leaving out drafts; None when it has had no run"
    )
    last_run: ImageRunRecord | None = Field(
        description="Its last run, with the request it was given, leaving out drafts, which leave its file as it is"
    )
    design: ImageDesignStatus | None = Field(
        default=None, description="Its agent's last run, from `design_image`; None when it has had none"
    )
    drafting: list[str] = Field(default_factory=list, description="The drafts going on it now, by their run ids")


class ImageListing(BaseModel):
    """Every image in a workspace, in name order, and its folders."""

    workspace: Path = Field(description="The top-level directory of the user's project")
    directory: Path = Field(description=f"Where its images are kept: its {IMAGES_FOLDER}")
    data_directory: Path = Field(description="Where the tool keeps their versions and runs")
    images: list[ImageSummary]
    folders: list[str] = Field(
        description="Every folder in the directory, by its path with forward slashes, whether or not it holds an image"
    )
    unreadable: list[str] = Field(
        default_factory=list, description="Why each image whose data cannot be read was left out"
    )
    flow: ElevenLabsFlow | None = Field(
        default=None, description="The ElevenLabs flow its images are made on; None before the first made there"
    )
    credits: ElevenLabsCredits | None = Field(
        default=None, description="The ElevenLabs account's; None before the first image made there"
    )


class ImageRefusal(BaseModel):
    """A file or folder that could not be brought in, and why."""

    name: str = Field(description="Its name, and for one inside a folder brought in, its path from that folder")
    reason: str | None = Field(description="A stable name for the failure, as `ImageDesignError.reason` has it")
    message: str = Field(description="What went wrong and how to fix it")


class ImageImports(BaseModel):
    """What `import_images` brought in, and what it could not."""

    images: list[ImageSummary] = Field(description="The new images, in the order they came in")
    folders: list[str] = Field(
        description="The folders made for the folders brought in and those in them, by their paths with forward "
        "slashes, numbered where the name was taken"
    )
    refused: list[ImageRefusal]


class ImageMove(BaseModel):
    """An image whose file is under another name than the tool has for it."""

    name: str = Field(description="The name the tool had for the image")
    new_name: str = Field(description="Where its file is")


class ImageRelinking(BaseModel):
    """What `relink_images` found for the images whose files were moved outside the tool."""

    relinked: list[ImageMove] = Field(description="The images now kept under the name their file has")
    likely: list[ImageMove] = Field(
        description="Left as they are: the file has the image's file name but not what its current version holds"
    )
    gone: list[str] = Field(description="The images that still have no file, and no file that could be theirs")

    def describe(self) -> str:
        lines = [f"Relinked {move.name} to {move.new_name}." for move in self.relinked]
        lines += [
            f"{move.name} has no file, and {move.new_name} may be it, with other content than its current version. "
            f"To take it: image-design relink-images --likely {move.name}"
            for move in self.likely
        ]
        lines += [f"{name} has no file, and no file in the directory could be it." for name in self.gone]
        return "\n".join(lines) or "Every image has its file."


class ImageRequestImage(BaseModel):
    """One image a request sends."""

    role: ImageRequestRole = Field(
        description="`source` is the image being edited. Its marks go to the OpenAI API as `marks`, a layer beside "
        "it, and to ChatGPT and ElevenLabs as `marked-copy`, a copy of it with them drawn on"
    )
    path: Path | None = Field(description="The file it is read from; None for what the tool draws from the marks")


class ImageRequestPreview(BaseModel):
    """What a request to an image model would send, worked out without sending it or keeping anything."""

    method: ImageMethod
    name: str
    edits: bool = Field(description="Whether an image with that name exists, so the request edits it")
    prompt: str = Field(description="As the image model receives it")
    added: str | None = Field(
        description="What the tool adds after the prompt as written, such as what the marks are; None when it adds "
        "nothing"
    )
    images: list[ImageRequestImage] = Field(description="In the order they are sent")
    parameters: dict[str, str | int | bool] = Field(
        description="What the request sets, by the names the service gives them; what it leaves out is the service's "
        "choice. For ChatGPT, the image tool's `transparent_background`, and the `codex_model` and "
        "`reasoning_effort` that carry the request"
    )


class ImageActivity(BaseModel):
    """What happened to an image, run by run: each request, what its agent did, and how it ended."""

    name: str
    events: list[ImageEvent] = Field(
        description="In order; each run's begin with `started`, which has its request and its `run_folder`, the "
        "folder the files the request names are relative to"
    )
    status: ImageRunStatus | None = Field(description="The last run's status; None when it has had no run")
    cursor: str | None = Field(
        description="Pass as `after` to get only what happens from here on; None when the image has had no run"
    )


class ImageFrame(BaseModel):
    """One frame of an image, or of one of its versions."""

    index: int = Field(description="From 0, as `frame` names it in a request that edits the image")
    duration_ms: int = Field(description="How long it shows; 0 for a still image, and where the file gives none")
    path: Path | None = Field(default=None, description="The PNG written for it, when the frames were written out")


class ImageFrames(BaseModel):
    """The image's file, or one of its versions, frame by frame: one frame for a still image."""

    version: str | None = Field(description="The version; None for the image's file")
    path: Path = Field(description="Its file")
    width: int
    height: int
    frames: list[ImageFrame]

    def describe(self, name: str) -> str:
        count = len(self.frames)
        what = f"{name} {self.version}" if self.version else name
        if count == 1:
            head = f"{what}: {self.width}x{self.height}."
            path = self.frames[0].path
            return head if path is None else f"{head} Its frame: {path}"
        total = sum(frame.duration_ms for frame in self.frames)
        lines = [f"{what}: {count} frames of {self.width}x{self.height}, {total} ms in all.", ""]
        for frame in self.frames:
            written = f", {frame.path}" if frame.path is not None else ""
            lines.append(f"- {frame.index}: {frame.duration_ms} ms{written}")
        return "\n".join(lines)


class ImageView(ImageSummary):
    """An image, its versions, and how its last run went, with its file or one of its versions frame by frame."""

    viewed: ImageFrames | None = Field(
        description="The version asked for, else the image's file; None when it has no file, or one that cannot be read"
    )


class SvgPart(BaseModel):
    """A named group of a drawing."""

    id: str = Field(description="Its id, after the ids of the named groups it is in, joined by /")
    shapes: int = Field(description="The elements that draw in it")


class SvgCheck(BaseModel):
    """An SVG drawing measured against its budgets. It only reports: nothing passes or fails."""

    name: str
    path: Path
    budgets: SvgBudgets
    size: tuple[float, float] | None = Field(description="The width and height the SVG declares; None when it does not")
    view_box: tuple[float, float, float, float] | None = Field(description="Its viewBox; None when it has none")
    shapes: int = Field(description="The elements that draw, such as path, rect, circle, text, and use")
    colors: list[str] = Field(description="Each distinct color, as #rrggbb, or #rrggbbaa when it is see-through")
    bytes: int
    texts: int = Field(description="Text elements, which render with the fonts of the machine that renders them")
    parts: list[SvgPart]
    skipped: list[str] = Field(description="What resvg does not render, such as scripts and animation, with counts")

    def describe(self) -> str:
        width, height = self.budgets.canvas
        declared = "declares no size" if self.size is None else f"declares {self.size[0]:g}x{self.size[1]:g}"
        view_box = "no viewBox" if self.view_box is None else "viewBox " + " ".join(f"{n:g}" for n in self.view_box)
        colors = f": {', '.join(self.colors)}." if self.colors else "."
        lines = [
            f"Canvas: {width}x{height}. The SVG {declared}, with {view_box}.",
            f"Shapes: {self.shapes}.",
            f"Colors: {len(self.colors)}{colors}",
            f"Bytes: {self.bytes:,}{_at_most(self.budgets.max_bytes)}.",
        ]
        if self.texts:
            lines.append(
                f"Text elements: {self.texts}. They render with the fonts of the machine that renders them, so they "
                "can look different elsewhere."
            )
        if self.parts:
            lines.append("Named parts:")
            lines.extend(f"- {part.id} ({part.shapes} shape{'' if part.shapes == 1 else 's'})" for part in self.parts)
        else:
            lines.append("Named parts: none. Put each part in a <g> with an id.")
        lines.append("Not rendered by resvg: " + (", ".join(self.skipped) + "." if self.skipped else "nothing."))
        return "\n".join(lines)


def _at_most(budget: int | None) -> str:
    return f" (at most {budget:,})" if budget is not None else ""
