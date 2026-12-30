"""Run one evaluation task in a fresh temporary workspace.

uv run site/evaluations/run.py 01-movies-on-the-pier --method openai --model gpt-image-2.6-flare
uv run site/evaluations/run.py 04-camper-van-sticker --method svg --model gpt-6.3-astra --reasoning-effort low
"""

import asyncio
import ctypes
from datetime import UTC, datetime
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time
import tomllib
from typing import Annotated, Any, Literal, TypedDict
from urllib.parse import quote

from pydantic import BaseModel, Field, PositiveInt, ValidationError
import typer

from image_design import lib
from image_design.schemas import (
    DEFAULT_REASONING_EFFORT,
    ELEVENLABS_IMAGE_MODELS,
    OPENAI_IMAGE_MODELS,
    AgentProvider,
    ElevenLabsImageModel,
    ImageDesignError,
    ReasoningEffort,
)

HERE = Path(__file__).resolve().parents[0]
TASKS = HERE / "tasks"
RESULTS = HERE / "results"
Method = Literal["openai", "elevenlabs", "chatgpt", "svg"]


class TaskCall(BaseModel, extra="forbid"):
    mode: Literal["create", "draw", "edit"]
    prompt: str
    references: list[str] = []


class Budgets(BaseModel, extra="forbid"):
    canvas: tuple[PositiveInt, PositiveInt]
    max_bytes: PositiveInt | None = None
    timeout_seconds: PositiveInt | None = None


class Task(BaseModel, extra="forbid"):
    title: str
    name: str = Field(pattern=r"^[a-z0-9-]+\.(png|svg)$")
    timeout_seconds: PositiveInt
    seeds: list[str] = Field(default_factory=list, max_length=1)
    budgets: Budgets | None = None
    transparent: bool = False
    calls: list[TaskCall] = Field(min_length=1)


class Target(BaseModel):
    method: Method
    model: str | None
    label: str
    agent_provider: AgentProvider | None = None
    agent_model: str | None = None
    reasoning_effort: ReasoningEffort | None = None
    transparent: bool = False

    def slug(self) -> str:
        return "-".join(part for part in (self.method, self.model, self.agent_model, self.reasoning_effort) if part)


def load_task(name: str, method: Method) -> Task:
    files = {path.stem: path for path in TASKS.glob("*.toml")}
    if name not in files:
        raise ImageDesignError(f"Unknown task {name}. Choose from {', '.join(sorted(files))}.")
    task = Task.model_validate(tomllib.loads(files[name].read_text(encoding="utf-8")))
    if method == "svg":
        if task.budgets is None:
            raise ImageDesignError(f"{name} has no SVG canvas. Choose a PNG method.")
        task.timeout_seconds = task.budgets.timeout_seconds or task.timeout_seconds
        task.name = Path(task.name).with_suffix(".svg").name
        if task.seeds and task.seeds[0].endswith(".png"):
            # SVG runs redraw a raster seed from a reference rather than editing the PNG in place.
            task.calls[0].references = task.seeds + task.calls[0].references
            task.seeds = []
            task.calls[0].mode = "draw"
        if task.calls[0].mode == "create":
            task.calls[0].mode = "draw"
    elif not task.name.endswith(".png"):
        raise ImageDesignError(f"{name} requires --method svg.")

    for index, call in enumerate(task.calls):
        expected = "edit" if index or task.seeds else ("draw" if method == "svg" else "create")
        if call.mode != expected or not call.prompt.strip():
            raise ImageDesignError(f"{name} call {index + 1} needs mode '{expected}' and a prompt.")
    assets_root = (TASKS / "assets").resolve()
    for asset in [*task.seeds, *(ref for call in task.calls for ref in call.references)]:
        path = (TASKS / asset).resolve()
        if not path.is_relative_to(assets_root) or not path.is_file():
            raise ImageDesignError(f"{name} needs {asset}. See {TASKS / 'assets' / 'README.md'}.")
    return task


def select_target(
    task: Task, method: Method, model: str | None, effort: ReasoningEffort | None, agent_model: str | None = None
) -> Target:
    if method == "svg" or agent_model:
        if method == "svg" and agent_model:
            raise ImageDesignError("For SVG, use --model alone to choose the agent.")
        agent_id = agent_model or model
        models = lib.list_intelligence_models(structured=True).models
        agent = next((item for item in models if item.id == agent_id), None)
        if agent is None:
            raise ImageDesignError("Choose an installed --model from image-design list-intelligence-models.")
        effort = effort or DEFAULT_REASONING_EFFORT
        if effort not in agent.reasoning_efforts:
            raise ImageDesignError(f"{agent_id} takes --reasoning-effort {', '.join(agent.reasoning_efforts)}.")
        if agent_model:
            target = select_target(task, method, model, None)
            target.agent_provider = agent.agent_provider
            target.agent_model = agent.id
            target.reasoning_effort = effort
            return target
        return Target(
            method=method,
            model=agent.id,
            label=agent.label,
            agent_provider=agent.agent_provider,
            reasoning_effort=effort,
            transparent=task.transparent,
        )
    if effort is not None:
        raise ImageDesignError("Use --reasoning-effort with --agent-model or --method svg.")
    if method == "chatgpt":
        if model is not None:
            raise ImageDesignError("Omit --model. ChatGPT chooses the image model.")
        return Target(method=method, model=None, label="ChatGPT", transparent=task.transparent)
    choices = OPENAI_IMAGE_MODELS if method == "openai" else ELEVENLABS_IMAGE_MODELS
    for choice in choices:
        if choice.id == model:
            transparent = task.transparent
            if isinstance(choice, ElevenLabsImageModel) and transparent:
                transparent = "transparent" in choice.settings.get("background", [])
                if not transparent:
                    typer.echo(f"{model} has no transparent background setting. Sending the prompt alone.", err=True)
            return Target(method=method, model=choice.id, label=choice.label, transparent=transparent)
    raise ImageDesignError(f"For {method}, choose --model from {', '.join(item.id for item in choices)}.")


class Request(TypedDict):
    prompt: str
    name: str
    workspace: Path
    references: list[Path]
    timeout_seconds: int


async def start(task: Task, call: TaskCall, target: Target, workspace: Path) -> lib.ImageRun:
    request = Request(
        prompt=call.prompt.strip(),
        name=task.name,
        workspace=workspace,
        references=[TASKS / ref for ref in call.references],
        timeout_seconds=task.timeout_seconds,
    )
    if target.method == "svg":
        if task.budgets is None or target.reasoning_effort is None:
            raise ImageDesignError("SVG runs require canvas budgets and a reasoning effort.")
        return await lib.draw_svg_image(
            **request,
            model=target.model,
            agent_provider=target.agent_provider,
            reasoning_effort=target.reasoning_effort,
            canvas=task.budgets.canvas,
            max_bytes=task.budgets.max_bytes,
        )
    if target.agent_model:
        if target.reasoning_effort is None:
            raise ImageDesignError("Directed runs require a reasoning effort.")
        return await lib.design_image(
            **request,
            model=target.agent_model,
            agent_provider=target.agent_provider,
            reasoning_effort=target.reasoning_effort,
            image_provider=target.method,
            image_model=target.model,
            background="transparent" if target.transparent else None,
        )
    if target.method == "chatgpt":
        return await lib.generate_chatgpt_image(**request, transparent=target.transparent)
    if target.method == "elevenlabs":
        return await lib.generate_elevenlabs_image(
            **request, model=target.model, background="transparent" if target.transparent else None
        )
    return await lib.generate_openai_image(
        **request, model=target.model, background="transparent" if target.transparent else None
    )


def generations(name: str, workspace: Path, parent: str) -> list[dict[str, Any]]:
    """Keep only provider usage and status; raw events also include local paths and account links."""
    events = lib.read_image_activity(name, workspace=workspace).events
    children = {
        event.run_id: event.data["method"]
        for event in events
        if event.kind == "started" and event.data.get("parent") == parent
    }
    return [
        {"method": children[event.run_id], "status": event.data.get("status"), "usage": event.data.get("usage")}
        for event in events
        if event.run_id in children and event.kind in ("finished", "failed")
    ]


async def evaluate(name: str, task: Task, target: Target, workspace: Path, output: Path) -> None:
    """Run all calls in order and save each call's final artifact before the next call edits it."""
    for seed in task.seeds:
        lib.import_image(TASKS / seed, name=task.name, workspace=workspace)
    calls = []
    for number, call in enumerate(task.calls, 1):
        typer.echo(f"{number}. {call.mode} started at {datetime.now():%H:%M:%S}")
        before = {v.id for i in lib.list_images(workspace).images if i.name == task.name for v in i.versions}
        began = time.perf_counter()
        run = await start(task, call, target, workspace)
        with lib.stopped_by_signals(run):
            result = await run.result()
        seconds = round(time.perf_counter() - began, 2)
        if result.status != "done":
            raise ImageDesignError(f"{call.mode} ended {result.status}. {result.error or 'No image returned.'}")
        if target.agent_model:
            current = lib.view_image(task.name, workspace=workspace)
            versions = [v for v in current.versions if v.id == current.current and v.id not in before]
        else:
            versions = result.versions
        if not versions:
            raise ImageDesignError(f"{call.mode} returned no new image version.")
        version = versions[0]
        final = number == len(task.calls)
        entry: dict[str, Any] = {
            "mode": call.mode,
            "prompt": call.prompt.strip(),
            "references": call.references,
            "seconds": seconds,
            "usage": result.usage.model_dump() if result.usage else None,
            "width": version.width,
            "height": version.height,
        }
        if target.method == "svg" and not final:
            preview = output / "stages" / f"{number:02}-{call.mode}.png"
            preview.parents[0].mkdir(parents=True, exist_ok=True)
            lib.export_svg_image(task.name, output=preview, workspace=workspace)
            entry["image"] = preview.relative_to(output).as_posix()
            entry["svg"] = lib.check_svg_image(task.name, workspace=workspace).model_dump(exclude={"path"})
        else:
            image = output / task.name if final else output / "stages" / f"{number:02}-{call.mode}{version.file.suffix}"
            image.parents[0].mkdir(parents=True, exist_ok=True)
            shutil.copyfile(version.file, image)
            entry["image"] = image.relative_to(output).as_posix()
            if target.method == "svg":
                preview = image.with_suffix(".png")
                lib.export_svg_image(task.name, output=preview, workspace=workspace)
                entry["preview"] = preview.relative_to(output).as_posix()
                entry["svg"] = lib.check_svg_image(task.name, workspace=workspace).model_dump(exclude={"path"})
        if target.agent_model:
            entry["generations"] = generations(task.name, workspace, run.run_id)
        calls.append(entry)
        typer.echo(f"{call.mode} done in {seconds:g} s")
    report = {
        "task": name,
        "title": task.title,
        "name": task.name,
        "seeds": task.seeds,
        **target.model_dump(),
        "timeout_seconds": task.timeout_seconds,
        "tool_version": lib.version(),
        "finished": datetime.now(UTC).isoformat(),
        "calls": calls,
    }
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


def _windows_short_path(path: Path) -> str | None:
    if sys.platform != "win32":
        return None
    raw = str(path)
    buf = ctypes.create_unicode_buffer(max(len(raw) + 1, 260))
    written = ctypes.windll.kernel32.GetShortPathNameW(raw, buf, len(buf))
    if written > len(buf):
        buf = ctypes.create_unicode_buffer(written)
        written = ctypes.windll.kernel32.GetShortPathNameW(raw, buf, len(buf))
    return buf.value if written else None


def _private_tokens(*paths: Path) -> set[bytes]:
    """Path spellings that must not appear in saved artifacts, including short and URL-encoded forms."""
    variants: set[str] = set()
    for path in paths:
        candidates = [path, path.resolve()]
        if (short := _windows_short_path(path.resolve())) is not None:
            candidates.append(Path(short))
        for item in candidates:
            raw = str(item)
            posix = item.as_posix()
            variants.update((raw, posix, raw.replace("\\", "\\\\"), quote(raw, safe=""), quote(posix, safe="/:")))
            if item.is_absolute():
                variants.add(item.as_uri())
    return {value.lower().encode() for value in variants if value}


def keep(output: Path, destination: Path, workspace: Path) -> None:
    """Replace an existing result only after all calls and privacy checks succeed."""
    private = _private_tokens(workspace, Path.home(), HERE.parents[1])
    for file in output.rglob("*"):
        if file.is_file():
            data = file.read_bytes().lower()
            if any(value in data for value in private):
                raise ImageDesignError(f"{file.name} contains a local path. No result was replaced.")
    previous = output.with_name("previous")
    destination.parents[0].mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if not (destination / "result.json").is_file():
            raise ImageDesignError(f"Move the unrelated folder {destination} before running this task.")
        destination.rename(previous)
    try:
        output.rename(destination)
    except OSError:
        if previous.exists():
            previous.rename(destination)
        raise


def main(
    task: Annotated[str, typer.Argument(help="Task filename without .toml.")],
    method: Annotated[Method, typer.Option()],
    model: Annotated[str | None, typer.Option(help="Image or SVG agent model ID. Omit for ChatGPT.")] = None,
    reasoning_effort: Annotated[ReasoningEffort | None, typer.Option(help="SVG or design agent effort.")] = None,
    check: Annotated[
        bool, typer.Option(help="Validate the task, assets, and model without running providers.")
    ] = False,
    agent_model: Annotated[str | None, typer.Option(help="Direct a PNG model with this design agent.")] = None,
) -> None:
    try:
        spec = load_task(task, method)
        target = select_target(spec, method, model, reasoning_effort, agent_model)
        destination = RESULTS / task / target.slug()
        if check:
            typer.echo(f"{spec.title} ({target.slug()}), {len(spec.calls)} call(s) -> {destination}")
            return
        RESULTS.mkdir(exist_ok=True)
        # Run outside the repo so agents do not read development instructions or prior results.
        with (
            TemporaryDirectory(prefix="image-design-") as work,
            TemporaryDirectory(dir=RESULTS, prefix=".run-tmp-") as tmp,
        ):
            workspace = Path(work).resolve()
            output = Path(tmp) / "result"
            asyncio.run(evaluate(task, spec, target, workspace, output))
            keep(output, destination, workspace)
        typer.echo(f"Kept in {destination}")
    except (ImageDesignError, OSError, ValidationError, tomllib.TOMLDecodeError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from None


if __name__ == "__main__":
    typer.run(main)
