"""An image directory on disk: each image's file, and what the tool keeps for it in the data directory.

The data directory holds a folder per image, named by the image's id so it stays put when the image moves:

    images/<id>/image.json      the record, committed with the project
    images/<id>/image.py        for a drawn SVG, the script that builds it, committed with its image.py.lock
    images/<id>/versions.json   every version, and which one is in the image's file
    images/<id>/versions/       the versions' files, and a drawn SVG's scripts
    images/<id>/runs.json       every request on the image
    images/<id>/designs.json    every run of the image's agent
    images/<id>/links.jsonl     the image calls its agent made on other images
    images/<id>/runs/<run id>/  a run's events, the files it sent, its previews, and a draft's image
    images/<id>/work/           where an agent draws an SVG
    images/<id>/sessions/       the agents' sessions, which a later run can resume
    locks/                      which process is working on which image, and which is writing its runs.json
"""

import contextlib
from dataclasses import dataclass, field
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import secrets
import uuid

from pydantic import BaseModel, ValidationError

from image_design.schemas import (
    ImageDesignError,
    ImageDesignStatus,
    ImageMethod,
    ImageRecord,
    ImageRunRecord,
    ImageRuns,
    ImageSummary,
    ImageVersion,
    ImageVersions,
)
from image_design.shared.images import pictures
from image_design.shared.images.files import (
    FileFacts,
    Script,
    alive,
    file_facts,
    lock_path,
    read_atomically,
    read_events,
    read_script,
    write_atomically,
    write_script,
)
from image_design.shared.images.locks import GITIGNORE, LOCKS, holding, make_data_directory, release_lock, take_lock
from image_design.shared.images.names import (
    DATA_FOLDER,
    KEPT_SUFFIXES,
    Found,
    directories,
    folder_name,
    found,
    found_names,
    free_name,
    resolve_workspace,
    validate_image_name,
    within,
)

IMAGES = "images"
RECORD = "image.json"
SCRIPT = "image.py"
VERSIONS = "versions.json"
RUNS = "runs.json"
DESIGNS = "designs.json"
LINKS = "links.jsonl"
EVENTS = "events.jsonl"
PROCESS_LOG = "process.log"
# The file in a draft's run folder that keeps its image, under the image's extension.
DRAFT = "draft"
SESSIONS = "sessions"
# What a summary says of a run whose process ended without ending it.
CRASHED = "The process running the request ended before the request did."

__all__ = [
    "CRASHED",
    "DATA_FOLDER",
    "DESIGNS",
    "DRAFT",
    "EVENTS",
    "GITIGNORE",
    "IMAGES",
    "KEPT_SUFFIXES",
    "LINKS",
    "LOCKS",
    "PROCESS_LOG",
    "RECORD",
    "RUNS",
    "SCRIPT",
    "SESSIONS",
    "VERSIONS",
    "FileFacts",
    "Found",
    "Script",
    "StoredImage",
    "alive",
    "directories",
    "file_facts",
    "find_design",
    "find_image",
    "folder_name",
    "found",
    "found_names",
    "found_summary",
    "free_name",
    "image_by_id",
    "image_name",
    "image_names",
    "kept_images",
    "load_designs",
    "load_runs",
    "lock_path",
    "make_data_directory",
    "new_image",
    "new_run_id",
    "read_atomically",
    "read_events",
    "read_script",
    "records",
    "refuse_designing",
    "release_lock",
    "require_image",
    "resolve_workspace",
    "save_record",
    "take_lock",
    "within",
    "write_atomically",
]


def image_name(name: str, root: Path, data: Path) -> str:
    """`name` with forward slashes, once it is known to be a path to an image inside `root` and outside `data`."""
    return validate_image_name(name, root, data, lambda: image_names(data))


@dataclass
class StoredImage:
    """An image's file and the data kept for it, as read from its folder in the data directory."""

    root: Path
    data: Path
    folder: Path
    record: ImageRecord
    versions: ImageVersions
    runs: list[ImageRunRecord]
    designs: list[ImageRunRecord] = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.record.name

    @property
    def path(self) -> Path:
        return self.root / self.record.name

    @property
    def runs_folder(self) -> Path:
        """Where each run keeps the files it was given and made, in a folder named by its id."""
        return self.folder / "runs"

    def run_folder(self, run_id: str) -> Path:
        return self.runs_folder / run_id

    def draft_file(self, run_id: str, suffix: str) -> Path:
        """Where a draft keeps its image, relative to the image's folder, as its record names it."""
        return self.run_folder(run_id).relative_to(self.folder) / f"{DRAFT}{suffix}"

    def save_versions(self) -> None:
        write_atomically(self.folder / VERSIONS, self.versions.model_dump_json(indent=2))

    def save_run(self, run: ImageRunRecord) -> None:
        """Keep `run`'s record as it is now in runs.json, leaving the records of every other run as they are there."""
        with holding(self.data / LOCKS / f"{self.record.id}-runs.lock"):
            kept = load_runs(self.folder) if (self.folder / RUNS).is_file() else []
            at = next((index for index, each in enumerate(kept) if each.id == run.id), None)
            if at is None:
                kept.append(run)
            else:
                kept[at] = run
            write_atomically(self.folder / RUNS, ImageRuns(runs=kept).model_dump_json(indent=2))
        self.runs = kept

    def save_designs(self) -> None:
        write_atomically(self.folder / DESIGNS, ImageRuns(runs=self.designs).model_dump_json(indent=2))

    def save_record(self) -> None:
        save_record(self.folder, self.record)

    def version(self, version_id: str) -> ImageVersion:
        for version in self.versions.versions:
            if version.id == version_id:
                return version
        known = ", ".join(version.id for version in self.versions.versions) or "none"
        raise ImageDesignError(
            f"Image {self.name} has no version {version_id!r}. Its versions: {known}.", "no-such-version", self.name
        )

    def add_version(
        self,
        content: bytes,
        suffix: str,
        method: ImageMethod,
        run_id: str | None,
        script: Script | None = None,
        drafts: list[str] | None = None,
    ) -> ImageVersion:
        """Keep `content` as the image's next version, and the script that built it, without touching the image's file."""
        picture = pictures.describe(content)
        if picture is None:
            raise ImageDesignError(
                f"What was made for {self.name} is not an image the tool can read, so it was not kept.",
                "not-an-image",
                self.name,
            )
        number = 1 + max((int(version.id[1:]) for version in self.versions.versions), default=0)
        file = Path("versions") / f"v{number}{suffix}"
        (self.folder / file).parent.mkdir(parents=True, exist_ok=True)
        (self.folder / file).write_bytes(content)
        kept_script: Path | None = None
        if script is not None:
            kept_script = file.with_suffix(".py")
            write_script(self.folder / kept_script, script)
        version = ImageVersion(
            id=f"v{number}",
            file=file,
            width=picture.width,
            height=picture.height,
            frames=picture.frames,
            sha256=hashlib.sha256(content).hexdigest(),
            method=method,
            run_id=run_id,
            created=datetime.now(UTC),
            script=kept_script,
            drafts=drafts or [],
        )
        self.versions.versions.append(version)
        self.save_versions()
        return version

    def publish(self, version: ImageVersion) -> None:
        """Put `version` in the image's file, and the script that built it, when it has one, in the image's image.py."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(self.path, (self.folder / version.file).read_bytes())
        if version.script is not None:
            write_script(self.folder / SCRIPT, read_script(self.folder / version.script))
        self.versions.current = version.id
        self.save_versions()

    def keep_hand_changes(self) -> None:
        """Keep the image's file as a version of its own when it is not the version the tool last put there."""
        if not self.path.is_file() or self.current_file_matches():
            return
        version = self.add_version(self.path.read_bytes(), self.path.suffix.lower(), "imported", None)
        self.versions.current = version.id
        self.save_versions()

    def current_file_matches(self) -> bool:
        """Whether the image's file holds the version the tool last put there."""
        if self.versions.current is None or not self.path.is_file():
            return False
        current = self.version(self.versions.current)
        return hashlib.sha256(self.path.read_bytes()).hexdigest() == current.sha256

    def located(self, version: ImageVersion) -> ImageVersion:
        """`version` with the absolute paths of its files."""
        script = self.folder / version.script if version.script is not None else None
        return version.model_copy(update={"file": self.folder / version.file, "script": script})

    def last_run(self) -> ImageRunRecord | None:
        """The image's last run, leaving out drafts, which leave its file and versions as they are."""
        return next((run for run in reversed(self.runs) if run.draft is None), None)

    def running(self) -> ImageRunRecord | None:
        """The run working on the image, when its process is alive."""
        run = self.last_run()
        return run if run is not None and run.status == "running" and alive(run.pid) else None

    def drafting(self) -> list[ImageRunRecord]:
        """The drafts going on the image, whose processes are alive."""
        return [run for run in self.runs if run.draft is not None and run.status == "running" and alive(run.pid)]

    def designing(self) -> ImageRunRecord | None:
        """The run of the image's agent, when one is working and its process is alive."""
        run = self.designs[-1] if self.designs else None
        return run if run is not None and run.status == "running" and alive(run.pid) else None

    def design_status(self) -> ImageDesignStatus | None:
        """How the last run of the image's agent went, with one whose process ended without ending it as failed."""
        run = self.designs[-1] if self.designs else None
        if run is None:
            return None
        return ImageDesignStatus(
            run_id=run.id,
            status="failed" if run.status == "running" and not alive(run.pid) else run.status,
            started=run.started,
            session_id=run.session_id,
            agent_provider=run.agent_provider,
        )

    def link(self, image_id: str, run_id: str) -> None:
        """Note that the image's agent made the run `run_id` on the image `image_id`, so this image's activity has it."""
        line = json.dumps({"image": image_id, "run": run_id}) + "\n"
        with (self.folder / LINKS).open("a", encoding="utf-8") as links:
            links.write(line)

    def linked(self) -> list[tuple[str, str]]:
        """Each run the image's agent made on another image, as that image's id and the run's, in the order made."""
        try:
            lines = read_atomically(self.folder / LINKS).splitlines()
        except FileNotFoundError:
            return []
        found_links: list[tuple[str, str]] = []
        for line in lines:
            with contextlib.suppress(ValueError, KeyError, TypeError):
                entry = json.loads(line)
                found_links.append((str(entry["image"]), str(entry["run"])))
        return found_links

    def summary(self) -> ImageSummary:
        last = self.last_run()
        if last is not None and last.status == "running" and not alive(last.pid):
            last = last.model_copy(update={"status": "failed", "error": CRASHED})
        facts = file_facts(self.path)
        current = self.versions.current
        matches = facts is not None and current is not None and self.version(current).sha256 == facts.sha256
        return _summary(
            self.name,
            self.record.id,
            self.path,
            facts,
            current=current if matches else None,
            versions=[self.located(version) for version in self.versions.versions],
            last_run=last,
            design=self.design_status(),
            drafting=[run.id for run in self.drafting()],
        )


def find_image(root: Path, data: Path, name: str) -> StoredImage | None:
    """The image named `name`, ignoring case as Windows and macOS do, when the tool keeps data for it."""
    wanted = name.casefold()
    for folder in _image_folders(data):
        record = _read(folder / RECORD, ImageRecord)
        if record.name.casefold() == wanted:
            return _load(root, data, folder, record)
    return None


def image_by_id(root: Path, data: Path, image_id: str) -> StoredImage | None:
    """The image whose data is kept under `image_id`, whatever its name is now."""
    folder = data / IMAGES / image_id
    if not (folder / RECORD).is_file():
        return None
    return _load(root, data, folder, _read(folder / RECORD, ImageRecord))


def find_design(root: Path, data: Path, run_id: str) -> tuple[StoredImage, ImageRunRecord] | None:
    """The run of an image's agent with this id, and the image it is kept with."""
    for folder in _image_folders(data):
        for run in load_designs(folder):
            if run.id == run_id:
                return _load(root, data, folder, _read(folder / RECORD, ImageRecord)), run
    return None


def require_image(root: Path, data: Path, name: str) -> StoredImage:
    image = find_image(root, data, image_name(name, root, data))
    if image is None:
        known = ", ".join(image_names(data)) or "none"
        raise ImageDesignError(
            f"There is no image named {name!r} in {root} that the tool keeps data for. The images it does: {known}. "
            "Name one of them, or pass the --workspace it was made in.",
            "no-such-image",
            name,
        )
    return image


def new_image(root: Path, data: Path, name: str) -> StoredImage:
    """Start keeping data for the image named `name`."""
    make_data_directory(data)
    record = ImageRecord(id=uuid.uuid4().hex, name=name, created=datetime.now(UTC))
    folder = data / IMAGES / record.id
    folder.mkdir(parents=True)
    image = StoredImage(root=root, data=data, folder=folder, record=record, versions=ImageVersions(), runs=[])
    image.save_versions()
    write_atomically(folder / RUNS, ImageRuns().model_dump_json(indent=2))
    image.save_record()
    return image


def image_names(data: Path) -> list[str]:
    return sorted(_read(folder / RECORD, ImageRecord).name for folder in _image_folders(data))


def kept_images(root: Path, data: Path) -> tuple[list[StoredImage], list[str]]:
    """Every image the tool keeps data for, and why each one whose data cannot be read is left out."""
    images: list[StoredImage] = []
    unreadable: list[str] = []
    for folder in _image_folders(data):
        try:
            images.append(_load(root, data, folder, _read(folder / RECORD, ImageRecord)))
        except ImageDesignError as error:
            unreadable.append(str(error))
    return images, unreadable


def records(data: Path) -> list[tuple[Path, ImageRecord]]:
    """Each image the tool keeps data for, as its folder in the data directory and its record."""
    return [(folder, _read(folder / RECORD, ImageRecord)) for folder in _image_folders(data)]


def save_record(folder: Path, record: ImageRecord) -> None:
    write_atomically(folder / RECORD, record.model_dump_json(indent=2, exclude_none=True))


def found_summary(root: Path, name: str) -> ImageSummary:
    """A file in the directory the tool keeps no data for yet, as an image with no versions."""
    return _summary(name, None, root / name, file_facts(root / name), current=None, versions=[], last_run=None)


def new_run_id() -> str:
    return f"{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"


def load_runs(folder: Path) -> list[ImageRunRecord]:
    return _read(folder / RUNS, ImageRuns).runs


def load_designs(folder: Path) -> list[ImageRunRecord]:
    return _read(folder / DESIGNS, ImageRuns).runs if (folder / DESIGNS).is_file() else []


def refuse_designing(folder: Path, name: str, doing: str) -> None:
    """Raise when an agent is working on the image kept in `folder`, which `doing` to it would pull out from under."""
    designs = load_designs(folder)
    run = designs[-1] if designs else None
    if run is not None and run.status == "running" and alive(run.pid):
        raise ImageDesignError(
            f"An agent is working on {name}. Wait for it to end, or stop it with `image-design cancel-image --name "
            f"{name}`, then {doing} again.",
            "already-running",
            name,
        )


def _summary(
    name: str,
    id: str | None,
    path: Path,
    facts: FileFacts | None,
    current: str | None,
    versions: list[ImageVersion],
    last_run: ImageRunRecord | None,
    design: ImageDesignStatus | None = None,
    drafting: list[str] | None = None,
) -> ImageSummary:
    picture = facts.picture if facts is not None else None
    return ImageSummary(
        name=name,
        id=id,
        path=path,
        width=picture.width if picture is not None else None,
        height=picture.height if picture is not None else None,
        frames=picture.frames if picture is not None else None,
        modified=facts.modified if facts is not None else None,
        sha256=facts.sha256 if facts is not None else None,
        current=current,
        versions=versions,
        status=last_run.status if last_run is not None else None,
        last_run=last_run,
        design=design,
        drafting=drafting or [],
    )


def _image_folders(data: Path) -> list[Path]:
    return sorted(path.parent for path in (data / IMAGES).glob(f"*/{RECORD}"))


def _load(root: Path, data: Path, folder: Path, record: ImageRecord) -> StoredImage:
    versions = _read(folder / VERSIONS, ImageVersions) if (folder / VERSIONS).is_file() else ImageVersions()
    runs = load_runs(folder) if (folder / RUNS).is_file() else []
    return StoredImage(
        root=root, data=data, folder=folder, record=record, versions=versions, runs=runs, designs=load_designs(folder)
    )


def _read[Model: BaseModel](path: Path, model: type[Model]) -> Model:
    try:
        return model.model_validate_json(read_atomically(path))
    except ValidationError as error:
        raise ImageDesignError(
            f"{path} is not an image-design {model.__name__} file: {error.errors()[0]['msg']}. Fix or remove it."
        ) from None
