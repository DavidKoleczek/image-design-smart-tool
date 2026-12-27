"""Process-safe file locks for claiming images, conversations, and runs.json writes."""

from collections.abc import Generator
import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

from image_design.schemas import ImageDesignError
from image_design.shared.images.files import REPLACE_ATTEMPTS, REPLACE_WAIT_SECONDS, alive

LOCKS = "locks"
GITIGNORE = Path(__file__).with_name("data.gitignore")
# A lock file is written just after it is made, so one still empty this soon after is being written, not abandoned.
LOCK_WRITE_SECONDS = 10
# A process holds an image's runs.json lock only while it reads and rewrites the file, which takes far less than this,
# so a lock older than this was left by a process that ended while it held it.
RUNS_HELD_SECONDS = 10


def make_data_directory(data: Path) -> None:
    """Make the data directory, with a .gitignore that commits only what a project needs from it."""
    data.mkdir(parents=True, exist_ok=True)
    if not (data / ".gitignore").exists():
        shutil.copyfile(GITIGNORE, data / ".gitignore")


def take_lock(data: Path, name: str, holder: str) -> Path:
    """Claim the image named `name` for `holder`, such as a run, so no other run works on it at the same time.

    The lock is a file only one process can create, so two requests at the same moment cannot both have it. One left
    by a process that has ended is taken over.
    """
    locks = data / LOCKS
    make_data_directory(data)
    locks.mkdir(exist_ok=True)
    path = locks / f"{hashlib.sha256(name.casefold().encode('utf-8')).hexdigest()[:16]}.lock"
    for _ in range(REPLACE_ATTEMPTS):
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            held_by = _lock_holder(path)
            if held_by is not None:
                raise ImageDesignError(
                    f"Image {name} is already being worked on by {held_by}. Wait for that run to end, or stop it with "
                    f"`image-design cancel-image --name {name}`.",
                    "already-running",
                    name,
                ) from None
            path.unlink(missing_ok=True)
            continue
        with os.fdopen(descriptor, "w", encoding="utf-8") as lock:
            json.dump({"pid": os.getpid(), "holder": holder, "name": name}, lock)
        return path
    raise ImageDesignError(f"Could not claim image {name}; another process keeps claiming it. Try again.", None, name)


def release_lock(path: Path, holder: str) -> None:
    """Give up a lock, when `holder` still has it."""
    try:
        claimed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if claimed.get("holder") == holder and claimed.get("pid") == os.getpid():
        path.unlink(missing_ok=True)


@contextlib.contextmanager
def holding(path: Path) -> Generator[None]:
    """Hold the lock at `path` while the block runs, waiting for a process that holds it to let it go."""
    path.parent.mkdir(parents=True, exist_ok=True)
    refused = 0
    while True:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            if _age(path) > RUNS_HELD_SECONDS:
                path.unlink(missing_ok=True)
            else:
                time.sleep(REPLACE_WAIT_SECONDS)
        except PermissionError:
            # Windows refuses to make a file in the moment another process removes one by that name.
            refused += 1
            if refused == REPLACE_ATTEMPTS:
                raise
            time.sleep(REPLACE_WAIT_SECONDS)
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def _lock_holder(path: Path) -> str | None:
    """The live process holding a lock, or None when the lock is abandoned."""
    try:
        claimed = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        # Being written by the process that just made it.
        return "another process" if _age(path) < LOCK_WRITE_SECONDS else None
    pid = claimed.get("pid")
    return f"process {pid}" if isinstance(pid, int) and alive(pid) else None


def _age(path: Path) -> float:
    try:
        return time.time() - path.stat().st_mtime
    except OSError:
        return LOCK_WRITE_SECONDS
