"""Atomic file I/O, JSONL event reading, script/lock files, cached file metadata, and process liveness checks."""

from datetime import UTC, datetime
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
from typing import NamedTuple

from pydantic import ValidationError

from image_design.schemas import ImageDesignError, ImageEvent
from image_design.shared.images import pictures

# uv writes a script's lock beside it, under the script's name with this added.
LOCK_SUFFIX = ".lock"
# Windows refuses to replace a file another process has open, such as a viewer reading runs.json, and to open one being
# replaced; both are brief.
REPLACE_ATTEMPTS = 20
REPLACE_WAIT_SECONDS = 0.05
# How many files' facts are remembered before the memory is emptied.
FACTS_KEPT = 2048


class Script(NamedTuple):
    """The image.py that builds a drawn SVG, and the lock uv keeps for its dependencies."""

    code: bytes
    lock: bytes | None


class FileFacts(NamedTuple):
    """What a summary says of an image's file."""

    sha256: str
    picture: pictures.Picture | None  # None when the file is not an image the tool can read
    modified: datetime


_facts: dict[tuple[str, int, int], FileFacts] = {}


def file_facts(path: Path) -> FileFacts | None:
    """What the file at `path` holds, or None when there is no file.

    Remembered by the file's size and when it was written, since a viewer lists a directory over and over and
    reading every image each time is slow.
    """
    try:
        status = path.stat()
        if not stat.S_ISREG(status.st_mode):
            return None
        key = (str(path), status.st_mtime_ns, status.st_size)
        if key not in _facts:
            content = path.read_bytes()
            if len(_facts) >= FACTS_KEPT:
                _facts.clear()
            _facts[key] = FileFacts(
                sha256=hashlib.sha256(content).hexdigest(),
                picture=pictures.describe(content),
                modified=datetime.fromtimestamp(status.st_mtime, UTC),
            )
        return _facts[key]
    except OSError:
        return None


def read_events(path: Path, offset: int = 0) -> tuple[list[ImageEvent], int]:
    """The events in a run's events.jsonl past `offset`, and the offset to read on from.

    Only whole lines are read, so a line its run is still writing waits for the next read.
    """
    try:
        with path.open("rb") as events:
            events.seek(offset)
            content = events.read()
    except FileNotFoundError:
        return [], offset
    end = content.rfind(b"\n") + 1
    try:
        read = [ImageEvent.model_validate_json(line) for line in content[:end].splitlines() if line.strip()]
    except ValidationError as error:
        raise ImageDesignError(
            f"{path} holds a line that is not an image-design event: {error.errors()[0]['msg']}. Remove that line."
        ) from None
    return read, offset + end


def read_atomically(path: Path) -> str:
    # Windows refuses to open a file in the moment another process replaces it, as write_atomically does.
    for _ in range(REPLACE_ATTEMPTS - 1):
        try:
            return path.read_text(encoding="utf-8")
        except PermissionError:
            time.sleep(REPLACE_WAIT_SECONDS)
    return path.read_text(encoding="utf-8")


def write_atomically(path: Path, content: str | bytes) -> None:
    # Written aside and renamed, because other processes read it while this one writes it. Each write has a file of its
    # own to rename, so two at once never take each other's.
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as file:
        partial = Path(file.name)
        file.write(content.encode("utf-8") if isinstance(content, str) else content)
    try:
        for attempt in range(REPLACE_ATTEMPTS):
            try:
                partial.replace(path)
                return
            except PermissionError:
                if attempt == REPLACE_ATTEMPTS - 1:
                    raise
                time.sleep(REPLACE_WAIT_SECONDS)
    finally:
        partial.unlink(missing_ok=True)


def lock_path(script: Path) -> Path:
    return script.with_name(script.name + LOCK_SUFFIX)


def read_script(path: Path) -> Script:
    """The script at `path` and its lock, which is None when there is none."""
    lock = lock_path(path)
    return Script(path.read_bytes(), lock.read_bytes() if lock.is_file() else None)


def write_script(path: Path, script: Script) -> None:
    write_atomically(path, script.code)
    lock = lock_path(path)
    if script.lock is None:
        lock.unlink(missing_ok=True)
    else:
        write_atomically(lock, script.lock)


def alive(pid: int) -> bool:
    """Whether a process with this id is running."""
    if sys.platform == "win32":
        import ctypes

        # os.kill on Windows terminates the process rather than probing it, so ask the kernel instead.
        process_query_limited_information = 0x1000
        still_active = 259
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(process_query_limited_information, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            return bool(kernel32.GetExitCodeProcess(handle, ctypes.byref(code))) and code.value == still_active
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
