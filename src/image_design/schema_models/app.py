"""Schemas for app settings, per-workspace state, references, and workspaces."""

from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from image_design.schema_models.core import AgentProvider, ReasoningEffort
from image_design.schema_models.images import ImageListing, ImageModelChoice, ImageMove, ImageProvider
from image_design.schema_models.providers import OpenAIImageBackground, OpenAIImageComplexity, OpenAIImageQuality

ThemePreference = Literal["system", "light", "dark"]
AppMethod = Literal["model", "svg"]
ImagesView = Literal["details", "grid"]
ImagesSort = Literal["name", "latest"]
AppImageKind = Literal["image", "animation"]
AppFolderShows = Literal["files", "dialog"]


class PaneLayout(BaseModel):
    """One side pane of the app at one of its widths: how wide it is, and whether it shows."""

    size: int | None = Field(default=None, ge=0, description="Its width in pixels; None for the default")
    open: bool = True


class AppLayout(BaseModel):
    """The app's side panes at one of its widths."""

    images: PaneLayout = Field(default_factory=PaneLayout)
    request: PaneLayout = Field(default_factory=PaneLayout)


class DialogSize(BaseModel):
    """How large the person made one of the app's dialogs."""

    width: int | None = Field(default=None, ge=1, description="In pixels; None for the dialog's own")
    height: int | None = Field(default=None, ge=1, description="In pixels; None for the dialog's own")


class AppSettings(BaseModel):
    """app-settings.json in the user's config directory: how the person set up the app, the same in every workspace."""

    theme: ThemePreference = Field(default="system", description="`system` follows the host's theme")
    images_view: ImagesView = Field(
        default="details", description="How Your images lists them: a file tree with columns, or a grid of previews"
    )
    images_sort: ImagesSort = Field(
        default="name",
        description="The order Your images lists each folder in: by name, or the latest changed first",
    )
    advanced: bool = Field(default=False, description="Whether a request's advanced options show")
    wide: AppLayout = Field(default_factory=AppLayout, description="The panes from 1100 pixels wide")
    medium: AppLayout = Field(default_factory=AppLayout, description="The panes from 640 to 1100 pixels wide")
    dialogs: dict[str, DialogSize] = Field(
        default_factory=dict, description="The dialogs the person resized, by the name the view has for each"
    )


def _with_provider(values: Any, provider: str, model: str) -> Any:
    """`values` with the image provider of the model picked, for a state kept before it was picked on its own."""
    if not isinstance(values, dict) or provider in values or not isinstance(values.get(model), str):
        return values
    choice = ImageModelChoice.model_validate(values[model])
    return {**values, provider: choice.provider, model: choice.model}


class AppImageRequest(BaseModel):
    """What the person last picked in the app for a request to an image model."""

    provider: ImageProvider | None = Field(default=None, description="None for the first that is set up")
    model: str | None = Field(
        default=None, description="An image model's ID. The provider's default goes for one it does not have, and None"
    )
    size: tuple[int, int] | None = Field(
        default=None, description="None for the service's choice, and on an edit the size of the image being edited"
    )
    quality: OpenAIImageQuality = "auto"
    format: str = Field(default=".png", description="The extension a new still image's name ends in")
    background: OpenAIImageBackground = "auto"
    kind: AppImageKind = Field(default="image", description="What a new image is: a still image, or an animation")
    frame_size: tuple[int, int] | None = Field(
        default=None, description="A new animation's size; None for the service's choice"
    )
    frames: int = Field(default=8, ge=1, description="How many frames a new animation has")
    frame_ms: int = Field(default=200, ge=1, description="How long each frame of a new animation shows")
    complexity: OpenAIImageComplexity | None = Field(default=None, description="None for the service's choice")
    compression: int = Field(default=100, ge=0, le=100, description="For a .jpg or .webp")
    aspect_ratio: str | None = Field(default=None, description="For ElevenLabs, as below; None for the tool's choice")
    resolution: str | None = Field(default=None, description="None for the tool's choice")
    thinking_level: str | None = Field(default=None, description="None for the service's choice")
    codex_model: str | None = Field(
        default=None, description="The Codex model that carries a request to ChatGPT; None for the default"
    )
    reasoning_effort: ReasoningEffort | None = Field(
        default=None, description="That model's reasoning effort; None for the default"
    )

    @model_validator(mode="before")
    @classmethod
    def _place_model(cls, values: Any) -> Any:
        return _with_provider(values, "provider", "model")


class AppSvgRequest(BaseModel):
    """What the person last picked in the app for drawing an SVG: the agent, and a new drawing's budgets."""

    agent_provider: AgentProvider | None = Field(default=None, description="None for the default")
    model: str | None = Field(default=None, description="The agent's model; None for the agent provider's default")
    reasoning_effort: ReasoningEffort | None = Field(default=None, description="None for the default")
    canvas: tuple[int, int] | None = Field(default=None, description="A new drawing's; None for the default")
    max_bytes: int | None = Field(default=None, ge=1, description="None for any")
    timeout_seconds: int | None = Field(default=None, ge=1, description="How long a run may take; None for no limit")


class AppDesignRequest(BaseModel):
    """What the person last picked in the app for the image's agent."""

    agent_provider: AgentProvider | None = Field(default=None, description="None for the default")
    model: str | None = Field(default=None, description="The agent's model; None for the agent provider's default")
    reasoning_effort: ReasoningEffort | None = Field(default=None, description="None for the default")
    image_provider: ImageProvider | None = Field(
        default=None, description="Where the agent makes its images; None for the first of the config's order set up"
    )
    image_model: str | None = Field(
        default=None, description="The image model it makes them with; None for the first of that order"
    )
    size: tuple[int, int] | None = Field(
        default=None, description="A new image's size, which the agent passes to its calls; None for its own choice"
    )
    aspect_ratio: str | None = Field(default=None, description="A new image's, as `size` is, where the model takes one")
    resolution: str | None = Field(default=None, description="A new image's, as `size` is, where the model takes one")
    quality: OpenAIImageQuality | None = Field(
        default=None,
        description="What the agent passes to its calls, on an edit too, where the model takes it, as those below; "
        "None for its own choice",
    )
    complexity: OpenAIImageComplexity | None = None
    background: OpenAIImageBackground | None = None
    thinking_level: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _place_model(cls, values: Any) -> Any:
        return _with_provider(values, "image_provider", "image_model")


class AppFolder(BaseModel):
    """A folder the person pinned in the app to find references in."""

    path: Path
    shows: AppFolderShows = Field(
        default="files",
        description="`files` lists its images in the app, and `dialog` opens the platform's file dialog in it",
    )


class AppTab(BaseModel):
    """An image open in a tab of the app."""

    name: str = Field(description="The image's path in the directory, with forward slashes")
    preview: bool = Field(
        default=False, description="Whether the next image opened takes its place, since nothing was done in it yet"
    )


class ReferenceEntry(BaseModel):
    """An image file the app offers as a reference."""

    name: str
    path: Path
    width: int | None = Field(description="None for a drawing, which has no size in pixels, or a file not read")
    height: int | None


class FolderReference(ReferenceEntry):
    """An image in a folder pinned to show its files, or in a folder inside it."""

    folder: str = Field(description="The folder it is in, from the pinned one, with forward slashes; empty for the top")


class ReferenceFolderPage(BaseModel):
    """Some of the images in a folder pinned to show its files, in the order the folder lists them."""

    entries: list[FolderReference]
    after: str | None = Field(
        description="Where the next page starts, to pass back as `after`; None once every image is listed"
    )


class ReferenceLibrary(BaseModel):
    """The references the app offers besides the images in its directory, of what is still there."""

    pinned: list[ReferenceEntry]
    used: list[ReferenceEntry] = Field(description="What requests sent from the app were given, newest first")


class UsedReference(BaseModel):
    """A reference a request sent from the app was given: the name it had, and where the file is now."""

    name: str
    path: Path


class UsedReferences(BaseModel):
    """app/used.json in a data directory: what requests sent from the app were given as references."""

    used: list[UsedReference] = Field(default_factory=list, description="Newest first")


class AppState(BaseModel):
    """app/app.json in a data directory: what the person last picked in the app for the images there."""

    method: AppMethod = Field(
        default="model",
        description="The way a new image was last made, which the next one starts on: an image model, or drawing an "
        "SVG",
    )
    request: AppImageRequest = Field(default_factory=AppImageRequest)
    svg: AppSvgRequest = Field(default_factory=AppSvgRequest)
    design: AppDesignRequest = Field(default_factory=AppDesignRequest)
    closed_folders: list[str] = Field(
        default_factory=list, description="The folders closed in Your images, by their paths with forward slashes"
    )
    pins: list[Path] = Field(default_factory=list, description="The image files pinned as references, newest first")
    folders: list[AppFolder] = Field(default_factory=list, description="The folders pinned to find references in")
    tabs: list[AppTab] = Field(default_factory=list, description="The images open in tabs, in the order they show")
    shown: str | None = Field(
        default=None,
        description="The image the app showed last, which it opens on. `show_image` and `open_app` set it, and a "
        "save keeps it as it is",
    )


class AppImages(ImageListing):
    """The images as the app lists them: every image in its directory, and the one it showed last."""

    shown: str | None = Field(description="None when the app has shown none, or that image is gone")
    likely: list[ImageMove] = Field(
        default_factory=list,
        description="The images with no file that `relink_image` can point at the file that may be theirs",
    )


class AppFolders(BaseModel):
    """Where the app keeps what it remembers."""

    settings: Path = Field(description="The person's settings and the workspaces they opened, the same everywhere")


class OpenedWorkspaces(BaseModel):
    """app-workspaces.json in the user's config directory: the workspaces opened in the app, for any app to offer."""

    workspaces: list[Path] = Field(default_factory=list, description="Newest first, each once, at most 20")


class RecentWorkspace(BaseModel):
    """A workspace opened in the app before."""

    path: Path = Field(description="Absolute")
    missing: bool = Field(description="Whether it is no longer a folder on this machine")


class AppWorkspaces(BaseModel):
    """The workspace the app shows, and the ones it can switch to."""

    current: Path | None = Field(description="None before one is picked, or once its folder is gone")
    recent: list[RecentWorkspace] = Field(description="Those opened in the app, newest first")
