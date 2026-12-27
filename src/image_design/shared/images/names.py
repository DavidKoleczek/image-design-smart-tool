"""Workspace resolution, directory scanning, and image/folder name validation."""

from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import NamedTuple

from image_design.schemas import IMAGE_FORMATS, IMAGES_FOLDER, SVG_SUFFIX, ImageDesignError

DATA_FOLDER = ".agents"
# Every extension an image's name can end in.
KEPT_SUFFIXES = (*IMAGE_FORMATS, SVG_SUFFIX)


class Found(NamedTuple):
    """What is in a directory, whoever put it there, by paths with forward slashes."""

    names: list[str]  # every image file
    folders: list[str]  # every folder, whether or not it holds an image


def resolve_workspace(workspace: Path | None) -> Path:
    """The workspace as an absolute path, the working directory when None, refusing one that is not a folder.

    An image directory given in its place stands for its workspace, the folder that holds it.
    """
    resolved = (workspace or Path.cwd()).resolve()
    if resolved.name == IMAGES_FOLDER:
        resolved = resolved.parent
    if not resolved.is_dir():
        raise ImageDesignError(
            f"{resolved} is not a folder, so it cannot be the workspace. Pass the project's top-level directory as "
            "--workspace.",
            "no-such-workspace",
        )
    return resolved


def directories(workspace: Path | None) -> tuple[Path, Path]:
    """The image directory and the data directory of `workspace`, the working directory when None: its
    `.image-design`, and the `.agents` in that."""
    root = resolve_workspace(workspace) / IMAGES_FOLDER
    return root, root / DATA_FOLDER


def found(root: Path, data: Path) -> Found:
    """The image files and the folders in the directory, each in name order.

    Hidden files and folders are left out, and so is the data directory.
    """
    names: list[str] = []
    kept: list[str] = []
    if not root.is_dir():
        return Found(names, kept)
    for folder, folders, files in root.walk():
        folders[:] = [each for each in folders if not each.startswith(".") and (folder / each).resolve() != data]
        kept.extend((folder / each).relative_to(root).as_posix() for each in folders)
        names.extend(
            (folder / file).relative_to(root).as_posix()
            for file in files
            if not file.startswith(".") and Path(file).suffix.lower() in KEPT_SUFFIXES
        )
    return Found(sorted(names), sorted(kept, key=str.casefold))


def found_names(root: Path, data: Path) -> list[str]:
    """The name of every image file in the directory, whoever put it there."""
    return found(root, data).names


def within(name: str, folder: str) -> bool:
    """Whether the image or folder named `name` is inside the folder named `folder`, ignoring case."""
    return name.casefold().startswith(f"{folder.casefold()}/")


def free_name(name: str, taken: Callable[[str], bool]) -> str:
    """`name`, or when it is taken the first of `name (2)`, `name (3)`, and so on that is not.

    The number goes before an image's extension, as in `cactus (2).png`.
    """
    posix = PurePosixPath(name)
    image = posix.suffix.lower() in KEPT_SUFFIXES
    stem, suffix = (posix.stem, posix.suffix) if image else (posix.name, "")
    number, free = 2, name
    while taken(free):
        free = posix.with_name(f"{stem} ({number}){suffix}").as_posix()
        number += 1
    return free


def validate_image_name(name: str, root: Path, data: Path, known_names: Callable[[], list[str]]) -> str:
    """`name` with forward slashes, once it is known to be a path to an image inside `root` and outside `data`."""
    posix = PurePosixPath(name.replace("\\", "/"))
    if not posix.parts or Path(name).anchor or posix.is_absolute() or ".." in posix.parts:
        raise ImageDesignError(
            f"{name!r} cannot name an image. Use a path inside the directory, such as 'logo.png' or "
            "'concepts/cactus.png'.",
            "invalid-name",
            name,
        )
    if (root / posix).resolve().is_relative_to(data):
        raise ImageDesignError(
            f"{name!r} is inside the data directory, {data}, which holds the tool's own files. Choose another name.",
            "invalid-name",
            name,
        )
    if posix.suffix.lower() not in KEPT_SUFFIXES:
        raise ImageDesignError(
            f"{name!r} does not end in an image format the tool makes. End it in one of: {', '.join(KEPT_SUFFIXES)}.",
            "invalid-name",
            name,
        )
    problem = _unlisted(posix, "the image")
    # An image that already has such a name still answers to it, so it can be renamed to one that works.
    if problem is not None and not _known(posix.as_posix(), [*known_names(), *found_names(root, data)]):
        raise ImageDesignError(f"{name!r} {problem}. Choose another name.", "invalid-name", name)
    return posix.as_posix()


def folder_name(name: str, root: Path, data: Path) -> str:
    """`name` with forward slashes, once it is known to be a path to a folder inside `root` that a listing shows."""
    posix = PurePosixPath(name.replace("\\", "/"))
    if not posix.parts or Path(name).anchor or posix.is_absolute() or ".." in posix.parts:
        raise ImageDesignError(
            f"{name!r} cannot name a folder. Use a path inside the directory, such as 'concepts' or 'concepts/drafts'.",
            "invalid-name",
        )
    problem = _unlisted(posix, "a folder and the images in it")
    if problem is not None and not _known(posix.as_posix(), found(root, data).folders):
        raise ImageDesignError(f"{name!r} {problem}. Choose another name.", "invalid-name")
    folder = (root / posix).resolve()
    if folder.is_relative_to(data) or data.is_relative_to(folder):
        raise ImageDesignError(
            f"{name!r} holds the data directory, {data}, or is inside it. That is where the tool keeps its own files. "
            "Choose another name.",
            "invalid-name",
        )
    return posix.as_posix()


def _unlisted(posix: PurePosixPath, what: str) -> str | None:
    if any(part.startswith(".") for part in posix.parts):
        return f"has a part that starts with a dot, which hides {what} from every listing"
    if any(part.endswith((".", " ")) for part in posix.parts):
        return "has a part that ends in a dot or a space, which Windows drops from a name"
    return None


def _known(name: str, names: list[str]) -> bool:
    return name.casefold() in {each.casefold() for each in names}
