"""Multi-stream activity log reader with cursor pagination for an image's runs, agent runs, and linked calls."""

from pathlib import Path
from typing import NamedTuple

from image_design.schemas import ImageActivity, ImageDesignError, ImageEvent, ImageRunRecord
from image_design.shared.images.files import alive as process_alive
from image_design.shared.images.files import read_events
from image_design.shared.images.store import EVENTS, IMAGES, RUNS, StoredImage, directories, load_runs, require_image


def read_image_activity(name: str, workspace: Path | None = None, after: str | None = None) -> ImageActivity:
    """Every event of every run of the image's conversation, in the order they happened, or only those after `after`,
    a cursor an earlier call gave. The conversation is the image's calls, its agent's runs, and the calls that agent
    made on other images.

    Each of the three is a list runs are only added to, and several runs in one can be going at once, as drafts are.
    So the cursor has, for each list, how many of its runs were read, and each of those that may still add events with
    how far into its events the reader got. It stays good as more runs are added.
    """
    root, data = directories(workspace)
    image = require_image(root, data, name)
    streams = [
        [_Read(run.id, image.run_folder(run.id), run.pid) for run in image.runs],
        [_Read(run.id, image.run_folder(run.id), run.pid) for run in image.designs],
        _linked(image),
    ]
    events: list[ImageEvent] = []
    cursors: list[str] = []
    for stream, (seen, going) in zip(streams, _positions(after, streams, image.name), strict=True):
        still: list[str] = []
        for index, run in enumerate(stream):
            if index < seen and run.id not in going:
                continue
            # Looked at before reading, so every event of a run whose process is seen to have ended is read here.
            gone = run.pid is None or not process_alive(run.pid)
            read, end = read_events(run.folder / EVENTS, going.get(run.id, 0))
            for event in read:
                if event.kind == "started":
                    # Where the run's folder is now, which is not where it started for a copy or a project that moved.
                    event.data["run_folder"] = str(run.folder)
            events.extend(read)
            if not gone and not any(event.kind in ("finished", "failed") for event in read):
                still.append(f"{run.id}:{end}")
        cursors.append(",".join([str(len(stream)), *still]) if stream else "")
    # Sorted stably, so each run's events stay in the order it wrote them.
    events.sort(key=lambda event: event.time)
    cursor = "|".join(cursors).rstrip("|") or None
    return ImageActivity(name=image.name, events=events, status=image.summary().status, cursor=cursor)


class _Read(NamedTuple):
    id: str
    folder: Path
    pid: int | None


def _linked(image: StoredImage) -> list[_Read]:
    """The calls the image's agent made on other images, in the order made."""
    records: dict[str, dict[str, ImageRunRecord]] = {}
    found: list[_Read] = []
    for image_id, run_id in image.linked():
        folder = image.data / IMAGES / image_id
        if image_id not in records:
            records[image_id] = {run.id: run for run in load_runs(folder)} if (folder / RUNS).is_file() else {}
        run = records[image_id].get(run_id)
        found.append(_Read(run_id, folder / "runs" / run_id, run.pid if run is not None else None))
    return found


def _positions(after: str | None, streams: list[list[_Read]], name: str) -> list[tuple[int, dict[str, int]]]:
    """Where to read each of an image's lists of runs from."""
    parts = (after or "").split("|")
    parts += [""] * (len(streams) - len(parts))
    if len(parts) > len(streams):
        raise _not_a_cursor(after, name)
    positions: list[tuple[int, dict[str, int]]] = []
    for part, stream in zip(parts, streams, strict=True):
        if not part:
            positions.append((0, {}))
            continue
        first, *entries = part.split(",")
        ids = [run.id for run in stream]
        if not first.isdigit():
            entries = [first]
        going: dict[str, int] = {}
        for entry in entries:
            run_id, _, read_to = entry.rpartition(":")
            if run_id not in ids or not read_to.isdigit():
                raise _not_a_cursor(after, name)
            going[run_id] = int(read_to)
        seen = int(first) if first.isdigit() else ids.index(next(iter(going))) + 1
        if seen > len(stream):
            raise _not_a_cursor(after, name)
        positions.append((seen, going))
    return positions


def _not_a_cursor(after: str | None, name: str) -> ImageDesignError:
    return ImageDesignError(
        f"{after!r} is not a cursor read_image_activity gave for {name}. Pass the cursor of an earlier call, or leave "
        "out after to read from the start.",
        "invalid-request",
        name,
    )
