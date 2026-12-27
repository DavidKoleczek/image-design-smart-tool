"""Workspace state, dialog coordination, reference authorization, and capability callbacks for the app's MCP server."""

import asyncio
from collections.abc import Awaitable, Callable
import contextlib
from dataclasses import dataclass
import hashlib
from pathlib import Path, PurePosixPath
import threading
import time
from typing import Any, NamedTuple

from mcp.types import BlobResourceContents, Tool
from pydantic import ValidationError

from image_design.capabilities.app import library, uploads
from image_design.capabilities.app.resources import (
    IMAGE_TYPES,
    is_frame_resource,
    is_preview_resource,
    read_frame_resource,
    read_image_resource,
    read_preview_resource,
    read_reference_resource,
    reference_path,
)
from image_design.capabilities.app.settings import follow_move, read_app_state, show_image
from image_design.capabilities.app.windows_app import WindowsAppAddress
from image_design.capabilities.app.workspaces import (
    forget_workspace,
    last_workspace,
    read_app_workspaces,
    record_workspace,
)
from image_design.schemas import (
    AgentProviders,
    AppImages,
    AppWorkspaces,
    ImageActivity,
    ImageDesignConfig,
    ImageDesignError,
    ImageImports,
    ImageListing,
    ImageMethods,
    ImageModelChoice,
    ImageMove,
    ImageProviders,
    ImageRelinking,
    ImageRequestPreview,
    ImageSummary,
    ImageView,
    Mark,
    OpenAIKeyStatus,
    ReferenceEntry,
    ReferenceFolderPage,
    UsedReference,
)
from image_design.shared.images import pictures
from image_design.shared.images.runs import ImageRun
from image_design.shared.images.store import IMAGES, directories, resolve_workspace

ORIGIN = "app"
EXPORT_TITLE = "Export the drawing"


class Shown(NamedTuple):
    """The workspace a call works in to its end, with its image directory and data directory."""

    workspace: Path
    root: Path
    data: Path


@dataclass(frozen=True)
class ImageCallbacks:
    """Library callbacks that list, view, organize, and manage images and folders."""

    list_images: Callable[[Path], ImageListing]
    view_image: Callable[[str, str | None, Path | None, Path], ImageView]
    move_image: Callable[[str, str, Path, bool], ImageSummary]
    copy_image: Callable[[str, str, Path, bool], ImageSummary]
    import_image: Callable[[Path, str | None, Path, bool], ImageSummary]
    import_images: Callable[[list[Path], str | None, Path], ImageImports]
    delete_image: Callable[[str, Path], None]
    create_folder: Callable[[str, Path, bool], str]
    move_folder: Callable[[str, str, Path, bool], str]
    delete_folder: Callable[[str, Path], list[str]]
    relink_images: Callable[[list[str] | None, Path], ImageRelinking]
    restore_image_version: Callable[[str, str, Path], ImageSummary]
    read_image_activity: Callable[[str, Path, str | None], ImageActivity]
    cancel_image: Callable[[str, Path], None]


@dataclass(frozen=True)
class GenerationCallbacks:
    """Library callbacks that generate, design, draw, preview, steer, and export images."""

    list_image_methods: Callable[[], ImageMethods]
    generate_openai_image: Callable[..., Awaitable[ImageRun]]
    generate_chatgpt_image: Callable[..., Awaitable[ImageRun]]
    generate_elevenlabs_image: Callable[..., Awaitable[ImageRun]]
    preview_openai_image_request: Callable[..., ImageRequestPreview]
    preview_chatgpt_image_request: Callable[..., ImageRequestPreview]
    preview_elevenlabs_image_request: Callable[..., ImageRequestPreview]
    draw_svg_image: Callable[..., Awaitable[ImageRun]]
    steer_svg_image: Callable[..., None]
    design_image: Callable[..., Awaitable[ImageRun]]
    steer_image: Callable[..., None]
    export_svg_image: Callable[[str, Path, float, str | None, Path], Path]


@dataclass(frozen=True)
class ProviderCallbacks:
    """Library callbacks for keys, config, and agent/image providers."""

    openai_api_key_status: Callable[[], OpenAIKeyStatus]
    save_openai_api_key: Callable[[str], None]
    clear_openai_api_key: Callable[[], None]
    read_config: Callable[[], ImageDesignConfig]
    update_config: Callable[[list[ImageModelChoice | str] | None], ImageDesignConfig]
    list_image_providers: Callable[[], ImageProviders]
    sign_in_elevenlabs: Callable[[], None]
    list_agent_providers: Callable[[], AgentProviders]


@dataclass
class PlatformCallbacks:
    """OS dialog, file manager, settings paths, and optional Windows tray app address."""

    choose_files: Callable[[Path, str, str], list[Path]]
    choose_folder: Callable[[Path, str, str, bool], Path | None]
    choose_save_path: Callable[[Path, str, str], Path | None]
    show_in_file_manager: Callable[[Path], None]
    ask_secret: Callable[[str, str], str | None]
    settings_path: Path
    workspaces_path: Path
    windows_app: WindowsAppAddress | None


class Showing:
    """Mutable state of what the app currently shows and the operations shared by its view tools and resources."""

    def __init__(
        self,
        workspace: Path | None,
        images: ImageCallbacks,
        generation: GenerationCallbacks,
        providers: ProviderCallbacks,
        platform: PlatformCallbacks,
    ) -> None:
        self.workspace = (
            resolve_workspace(workspace) if workspace is not None else last_workspace(platform.workspaces_path)
        )
        self.images = images
        self.generation = generation
        self.providers = providers
        self.platform = platform
        self.generate: dict[str, Callable[..., Awaitable[ImageRun]]] = {
            "generate_openai_image": generation.generate_openai_image,
            "generate_chatgpt_image": generation.generate_chatgpt_image,
            "generate_elevenlabs_image": generation.generate_elevenlabs_image,
            "draw_svg_image": generation.draw_svg_image,
            "design_image": generation.design_image,
        }
        self.steer: dict[str, Callable[..., None]] = {
            "steer_svg_image": generation.steer_svg_image,
            "steer_image": generation.steer_image,
        }
        self.preview: dict[str, Callable[..., ImageRequestPreview]] = {
            "preview_openai_image_request": generation.preview_openai_image_request,
            "preview_chatgpt_image_request": generation.preview_chatgpt_image_request,
            "preview_elevenlabs_image_request": generation.preview_elevenlabs_image_request,
        }
        # Whether a file or folder dialog is showing, so a second click does not show another.
        self._asking = False
        self.last_folder: Path | None = None
        self.chosen: set[Path] = set()
        self.uploads: set[str] = set()
        uploads.clear_old(time.time())
        self.listing: ImageListing | None = None
        self.relinked: tuple[object, list[ImageMove]] | None = None
        self._lock = threading.Lock()

    def clear_uploads(self) -> None:
        with self._lock:
            for upload in self.uploads:
                uploads.clear(upload)
            self.uploads.clear()

    def for_call(self, arguments: dict[str, Any]) -> Path | None:
        """The workspace the app shows as a call arrives, refusing a call sent for another."""
        current = self.workspace
        sent = arguments.get("workspace")
        if sent is not None and (current is None or Path(sent) != current):
            raise ImageDesignError(
                f"The app now shows {current or 'no workspace'}, so this call, sent for {sent}, was not made. Read "
                "`read_app_workspaces`, and call again for the workspace it shows.",
                "workspace-changed",
            )
        return current

    def switch(self, workspace: Path) -> None:
        """Show the images in `workspace`, or in the workspace of the image directory it names."""
        self.workspace = self.images.list_images(workspace).workspace
        self.listing = None
        self.last_folder = None

    def record_workspace(self) -> None:
        workspace = self.workspace
        if workspace is None:
            return
        with self._lock, contextlib.suppress(OSError):
            record_workspace(workspace, self.platform.workspaces_path)

    def workspaces(self) -> AppWorkspaces:
        return read_app_workspaces(self.workspace, self.platform.workspaces_path)

    def forget_workspace(self, workspace: Path) -> AppWorkspaces:
        try:
            with self._lock:
                forget_workspace(workspace.resolve(), self.platform.workspaces_path)
        except OSError as error:
            raise ImageDesignError(
                f"Could not forget {workspace} in {self.platform.workspaces_path}: {error}. Check that the folder can "
                "be written."
            ) from None
        return self.workspaces()

    def show_image_name(self, name: str) -> str:
        shown = require_shown(self.workspace)
        found = self.images.view_image(name, None, None, shown.workspace).name
        show_image(found, shown.data)
        return found

    def list_workspace(self, shown: Shown) -> AppImages:
        listing = self.images.list_images(shown.workspace)
        likely: list[ImageMove] = []
        unlinked = _unlinked(listing)
        if unlinked is not None:
            if self.relinked is None or self.relinked[0] != (shown.data, unlinked):
                found = self.images.relink_images(None, shown.workspace)
                for move in found.relinked:
                    self.follow_move(move.name, move.new_name, shown)
                if found.relinked:
                    listing = self.images.list_images(shown.workspace)
                self.relinked = ((shown.data, _unlinked(listing)), found.likely)
            likely = self.relinked[1]
        if shown.workspace == self.workspace:
            self.listing = listing
        state = read_app_state(shown.data).shown
        known = any(image.name == state for image in listing.images)
        return AppImages(**dict(listing), shown=state if known else None, likely=likely)

    def follow_move(self, old: str, new: str, shown: Shown) -> None:
        follow_move(old, new, shown.root, shown.data)
        library.follow_move(shown.data, shown.root / old, shown.root / new)

    def image_resource(self, uri: str, current: Path | None) -> BlobResourceContents:
        shown = require_shown(current)
        listing = self._kept_listing(shown)
        if listing is not None:
            try:
                return self._read_by(uri, listing)
            except ImageDesignError:
                pass
        return self._read_by(uri, self.list_workspace(shown))

    def _read_by(self, uri: str, listing: ImageListing) -> BlobResourceContents:
        if is_frame_resource(uri):
            return read_frame_resource(uri, listing)
        if not is_preview_resource(uri):
            return read_image_resource(uri, listing)

        def activity(name: str) -> ImageActivity:
            return self.images.read_image_activity(name, listing.workspace, None)

        return read_preview_resource(uri, listing, activity)

    def reference_resource(self, uri: str, current: Path | None) -> BlobResourceContents:
        return read_reference_resource(uri, self.as_reference(reference_path(uri), require_shown(current)))

    def _kept_listing(self, shown: Shown) -> ImageListing | None:
        listing = self.listing
        return listing if listing is not None and listing.workspace == shown.workspace else None

    def as_reference(self, path: Path, shown: Shown) -> Path:
        """`path`, once it is known to be an image the app offers as a reference in `shown`."""
        state = read_app_state(shown.data)
        listing = self._kept_listing(shown)
        if (
            path in state.pins
            or path in self.chosen
            or (
                ".." not in path.parts
                and any(folder.shows == "files" and path.is_relative_to(folder.path) for folder in state.folders)
            )
            or library.is_kept(shown.data, path)
            or library.is_used(shown.data, path)
            or self._kept_for_images(path, shown.data)
            or (listing is not None and any(image.path == path for image in listing.images))
            or any(image.path == path for image in self.list_workspace(shown).images)
        ):
            return path
        raise ImageDesignError(
            f"{path} is not an image the app offers as a reference. Pin it, pin the folder it is in, or choose it in "
            "the file dialog.",
            "not-a-reference",
        )

    def in_directory(self, name: str | None, root: Path) -> Path:
        if not name:
            return root
        posix = PurePosixPath(name.replace("\\", "/"))
        path = (root / posix).resolve()
        if Path(name).anchor or ".." in posix.parts or not path.is_relative_to(root) or not path.exists():
            raise ImageDesignError(
                f"{name!r} is not an image or folder in {root}. Name one by its path there, such as "
                "'concepts/cactus.png'.",
                "no-such-file",
            )
        return path

    def _kept_for_images(self, path: Path, data: Path) -> bool:
        try:
            kept = path.resolve().relative_to((data / IMAGES).resolve())
        except ValueError:
            return False
        return kept.parts[1:2] in {("versions",), ("runs",)} and path.suffix.lower() in IMAGE_TYPES

    def build_request(self, arguments: dict[str, Any], tool: Tool, shown: Shown) -> dict[str, Any]:
        request = {name: arguments[name] for name in tool.input_schema["properties"] if name in arguments}
        for pair in ("size", "canvas"):
            if isinstance(request.get(pair), list):
                request[pair] = tuple(request[pair])
        if "marks" in request:
            request["marks"] = [_mark(number, mark) for number, mark in enumerate(request["marks"], 1)]
        if "references" in request:
            request["references"] = [self._reference(reference, shown) for reference in request["references"]]
        if "mask" in request:
            request["mask"] = uploads.staged(request["mask"])
        return {**request, "workspace": shown.workspace}

    def _reference(self, reference: dict[str, Any], shown: Shown) -> Path:
        if "upload" in reference:
            return uploads.staged(reference["upload"])
        path = self.as_reference(Path(reference["path"]), shown)
        if "frame" not in reference:
            return path
        upload, frame = _frame_upload(reference), reference["frame"]
        reel = pictures.reel(path)
        if not isinstance(frame, int) or not 0 <= frame < reel.count:
            raise ImageDesignError(
                f"{path.name} has {reel.count} frame(s), so frame {frame!r} does not exist. Send a frame from 0 to "
                f"{reel.count - 1}.",
                "invalid-request",
            )
        self.uploads.add(upload)
        stem = Path(self._reference_name(path, shown)).stem
        return uploads.stage(upload, f"{stem}-frame-{frame + 1}.png", reel.png(frame))

    def _reference_name(self, path: Path, shown: Shown) -> str:
        if not self._kept_for_images(path, shown.data):
            return path.name
        return (
            _version_name(self._kept_listing(shown), path)
            or _version_name(self.list_workspace(shown), path)
            or path.name
        )

    def took_references(self, arguments: dict[str, Any], run: ImageRun, shown: Shown) -> list[Path]:
        given: list[UsedReference] = []
        for number, reference in enumerate(arguments.get("references") or [], 1):
            upload = _upload_of(reference)
            if upload is None:
                path = Path(reference["path"])
                given.append(UsedReference(name=self._reference_name(path, shown), path=path))
                continue
            name = uploads.staged(upload).name
            copies = sorted((run.folder / "runs" / run.run_id / "inputs").glob(f"reference-{number}.*"))
            if copies:
                given.append(UsedReference(name=name, path=copies[0]))
        library.remember_used(shown.data, given)
        self.clear_taken(arguments)
        return [each.path for each in given]

    def clear_taken(self, arguments: dict[str, Any]) -> None:
        taken = [_upload_of(reference) for reference in arguments.get("references") or []]
        for upload in [*filter(None, taken), *([arguments["mask"]] if "mask" in arguments else [])]:
            uploads.clear(upload)
            self.uploads.discard(upload)

    def entries(self, paths: list[Path]) -> list[dict[str, Any]]:
        found = (library.entry(path) for path in paths)
        return [entry.model_dump(mode="json") for entry in found if entry is not None]

    def pinned_folder(self, path: Path, after: str | None, data: Path) -> ReferenceFolderPage:
        pinned = [folder.path for folder in read_app_state(data).folders if folder.shows == "files"]
        if path not in pinned:
            raise ImageDesignError(
                f"{path} is not a folder pinned to show its files. Those pinned so are: "
                f"{', '.join(str(folder) for folder in pinned) or 'none'}.",
                "missing-folder",
            )
        return library.list_folder(path, after)

    def keep_upload(self, upload: str, data: Path) -> ReferenceEntry:
        kept = library.entry(library.keep(uploads.staged(upload), data))
        if kept is None:
            raise ImageDesignError(
                f"The upload {upload} could not be kept to pin it. Add the file again.", "bad-upload"
            )
        return kept

    async def in_dialog[Chosen](self, ask: Callable[[], Chosen]) -> Chosen:
        if self._asking:
            raise ImageDesignError(
                "A window asking for something is already open. Answer it first; it may be behind another window.",
                "dialog-open",
            )
        self._asking = True
        try:
            return await asyncio.to_thread(ask)
        finally:
            self._asking = False

    def dialog_folder(self, root: Path) -> Path:
        folder = self.last_folder
        return folder if folder is not None and folder.is_dir() else root

    async def export_svg(self, arguments: dict[str, Any], shown: Shown) -> str | None:
        name = arguments["name"]
        suggested = f"{PurePosixPath(name).stem}{arguments['format']}"
        chosen = await self.in_dialog(
            lambda: self.platform.choose_save_path(self.dialog_folder(shown.root), EXPORT_TITLE, suggested)
        )
        if chosen is None:
            return None
        self.last_folder = chosen.parent
        written = await asyncio.to_thread(
            self.generation.export_svg_image,
            name,
            chosen,
            arguments.get("scale", 1),
            arguments.get("version"),
            shown.workspace,
        )
        return str(written)

    def import_upload(self, arguments: dict[str, Any], shown: Shown) -> ImageSummary:
        upload = arguments["upload"]
        image = self.images.import_image(
            uploads.staged(upload),
            _in_folder(arguments.get("folder")),
            shown.workspace,
            bool(arguments.get("numbered")),
        )
        uploads.clear(upload)
        self.uploads.discard(upload)
        return image


def require_shown(workspace: Path | None) -> Shown:
    if workspace is None:
        raise ImageDesignError(
            "The app shows no workspace yet. Pick one in it, or open it with `workspace` naming the project's "
            "top-level directory.",
            "no-workspace",
        )
    if not workspace.is_dir():
        raise ImageDesignError(
            f"The workspace {workspace} is no longer a folder. Pick another in the app, or open it with `workspace`.",
            "no-such-workspace",
        )
    return Shown(workspace, *directories(workspace))


def _unlinked(listing: ImageListing) -> tuple[tuple[str, ...], tuple[tuple[str, str | None], ...]] | None:
    gone = tuple(
        image.name
        for image in listing.images
        if image.id is not None and image.modified is None and image.versions and image.status != "running"
    )
    free = tuple((image.name, image.sha256) for image in listing.images if image.id is None)
    return (gone, free) if gone and free else None


def _in_folder(folder: str | None) -> str | None:
    return f"{folder.rstrip('/')}/" if folder else None


def _version_name(listing: ImageListing | None, path: Path) -> str | None:
    for image in listing.images if listing is not None else []:
        for version in image.versions:
            if version.file == path:
                return f"{PurePosixPath(image.name).stem}-{version.id}{path.suffix}"
    return None


def _upload_of(reference: dict[str, Any]) -> str | None:
    if "upload" in reference:
        return reference["upload"]
    return _frame_upload(reference) if "frame" in reference else None


def _frame_upload(reference: dict[str, Any]) -> str:
    return hashlib.sha256(f"{reference['path']}:{reference['frame']}".encode()).hexdigest()[:32]


def _mark(number: int, mark: Any) -> Mark:
    try:
        return Mark.model_validate(mark)
    except ValidationError as error:
        problem = error.errors()[0]
        where = ".".join(str(part) for part in problem["loc"])
        raise ImageDesignError(f"Mark {number}: {where}: {problem['msg']}.", "invalid-request") from None
