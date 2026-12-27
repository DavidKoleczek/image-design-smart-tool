"""Shared Typer command classes, option parsers, output formatting, and run-following helpers for the CLI."""

from collections.abc import Callable, Coroutine
import json as json_module
from pathlib import Path
import re
from typing import Any

from pydantic import TypeAdapter, ValidationError
import typer

# Typer vendors Click, so a command that overrides Click's own hooks has to speak the vendored types, and since
# 0.29 an option it builds itself needs the type descriptor Typer would otherwise resolve from an annotation.
from typer._click import Context, Parameter
from typer._coercion import bool_flag_type_descriptor
from typer.core import TyperCommand, TyperOption
from typer.models import CommandFunctionType

from image_design import lib
from image_design.schemas import NOT_GIVEN, ImageEvent, ImageResult, ImageSummary, Mark, NotGiven

WORKSPACE_HELP = "The project's top-level directory, whose .image-design holds the images; here when omitted."
JSON_HELP = "Print JSON instead of text."
NUMBERED_HELP = "Take the next free name like it, such as 'cactus (2).png', when the name is taken."
DRAFT_HELP = (
    "Try the edit without changing the image: keep the result apart, as a draft add-image-version can keep later. "
    "Drafts can go at the same time."
)


class CapabilityCommand(TyperCommand):
    """Every capability answers `-h` with the generated summary and `--help` with its skill from the library."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["add_help_option"] = False
        super().__init__(*args, **kwargs)

    def get_params(self, ctx: Context) -> list[Parameter]:
        def short(ctx: Context, param: Parameter, value: bool) -> None:
            if value and not ctx.resilient_parsing:
                typer.echo(ctx.get_help())
                ctx.exit()

        def capability_skill(ctx: Context, param: Parameter, value: bool) -> None:
            if value and not ctx.resilient_parsing:
                typer.echo(lib.skill(self.name))
                ctx.exit()

        return [
            *super().get_params(ctx),
            TyperOption(
                param_decls=["-h"],
                type_descriptor=bool_flag_type_descriptor(),
                is_flag=True,
                is_eager=True,
                expose_value=False,
                callback=short,
                help="Terse summary of this capability.",
            ),
            TyperOption(
                param_decls=["--help"],
                type_descriptor=bool_flag_type_descriptor(),
                is_flag=True,
                is_eager=True,
                expose_value=False,
                callback=capability_skill,
                help="This capability's skill, for an agent about to call it.",
            ),
        ]


class SmartToolTyper(typer.Typer):
    """A Typer whose commands are CapabilityCommand by default, so a capability added later inherits the help split."""

    def command(
        self, *args: Any, cls: type[TyperCommand] | None = None, **kwargs: Any
    ) -> Callable[[CommandFunctionType], CommandFunctionType]:
        return super().command(*args, cls=cls or CapabilityCommand, **kwargs)


async def follow(starting: Coroutine[Any, Any, lib.ImageRun], detach: bool, as_json: bool) -> int:
    """Follow a run to its end, and return the exit code its end calls for."""
    run = await starting
    if detach:
        # The run goes on in its own process, so its start is all there is to print.
        print_event(await anext(run.events()), as_json)
        return 0
    with lib.stopped_by_signals(run):
        async for event in run.events():
            print_event(event, as_json)
        result = await run.result()
    if not as_json:
        for path in made(result):
            typer.echo(shown(path))
    return 0 if result.status == "done" else 1


async def follow_agent(starting: Coroutine[Any, Any, lib.DesignRun], detach: bool, as_json: bool) -> int:
    """Follow an image's agent to its end, and print what it said last and the image's path."""
    run = await starting
    if detach:
        print_event(await anext(run.events()), as_json)
        return 0
    said = ""
    with lib.stopped_by_signals(run):
        async for event in run.events():
            print_event(event, as_json)
            if event.kind == "agent" and event.data.get("kind") == "message":
                said = event.text
        result = await run.result()
    if not as_json:
        if said:
            typer.echo(said)
        if result.path.is_file():
            typer.echo(shown(result.path))
    return 0 if result.status == "done" else 1


def print_event(event: ImageEvent, as_json: bool) -> None:
    if as_json:
        # ASCII-escaped JSON is UTF-8 on any console encoding, and echo writes the line in one call and flushes it.
        typer.echo(json_module.dumps(event.model_dump(mode="json")))
    elif event.text:
        typer.echo(event.text, err=True)


def made(result: ImageResult) -> list[Path]:
    """The image's file for the first image a run made, and the version's own file for each after it, or a draft's."""
    if result.draft is not None:
        return [result.draft]
    if not result.versions:
        return []
    return [result.path, *(version.file for version in result.versions[1:])]


def shown(path: Path) -> str:
    """A path relative to the working directory when it is inside it, as a person would type it."""
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def describe(summary: ImageSummary) -> str:
    if not summary.versions:
        facts = [fact for fact in (holds(summary), dimensions(summary)) if fact]
        return f"{shown(summary.path)} {', '.join(facts)}."
    lines = [f"{shown(summary.path)} {holds(summary)}.", ""]
    for version in summary.versions:
        current = " (in the file)" if version.id == summary.current else ""
        frames = f", {version.frames} frames" if version.frames > 1 else ""
        lines.append(f"- {version.id}{current}: {version.width}x{version.height}{frames}, {version.method}")
    return "\n".join(lines)


def holds(summary: ImageSummary) -> str:
    """Which version is in the image's file, as far as the tool knows."""
    if summary.modified is None:
        return "has no file"
    if summary.current is not None:
        return f"holds {summary.current}"
    return "was changed by hand" if summary.versions else "has no versions yet"


def dimensions(summary: ImageSummary) -> str:
    if summary.width is None or summary.height is None:
        return ""
    frames = f", {summary.frames} frames" if summary.frames is not None and summary.frames > 1 else ""
    return f"{summary.width}x{summary.height}{frames}"


def parse_marks(path: Path | None) -> list[Mark] | None:
    """The marks in a JSON file, which holds a list of them."""
    if path is None:
        return None
    try:
        return TypeAdapter(list[Mark]).validate_json(path.read_bytes())
    except OSError as error:
        raise typer.BadParameter(f"{path} cannot be read: {error.strerror}.", param_hint="--marks") from None
    except ValidationError as error:
        problem = error.errors()[0]
        where = ".".join(str(part) for part in problem["loc"])
        raise typer.BadParameter(
            f"{path} is not a JSON list of marks: at {where or 'the top'}, {problem['msg']}.", param_hint="--marks"
        ) from None


def parse_size(typed: str | None, hint: str = "--size") -> tuple[int, int] | None:
    """A size as typed: WIDTHxHEIGHT."""
    if typed is None:
        return None
    match = re.fullmatch(r"(\d+)x(\d+)", typed.strip().lower())
    if match is None:
        raise typer.BadParameter(f"{typed!r} is not WIDTHxHEIGHT, such as 1024x1024.", param_hint=hint)
    return int(match[1]), int(match[2])


def parse_canvas(typed: str | None) -> tuple[int, int] | NotGiven:
    size = parse_size(typed, "--canvas")
    return NOT_GIVEN if size is None else size


def parse_budget(typed: str | None, hint: str) -> int | NotGiven | None:
    if typed is None:
        return NOT_GIVEN
    if typed.strip().lower() == "none":
        return None
    if not typed.strip().isdigit():
        raise typer.BadParameter(f"{typed!r} is not a number or none.", param_hint=hint)
    return int(typed)


def parse_limit(typed: str, hint: str) -> int | None:
    limit = parse_budget(typed, hint)
    return None if isinstance(limit, NotGiven) else limit


def parse_resume_session(typed: str) -> bool | str:
    lowered = typed.strip().lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    return typed.strip()
