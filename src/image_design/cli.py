import asyncio
from collections.abc import Callable, Coroutine
import contextlib
import io
import json as json_module
from pathlib import Path
import re
import sys
import time
from typing import Annotated, Any

from pydantic import TypeAdapter, ValidationError
import typer

# Typer vendors Click, so a command that overrides Click's own hooks has to speak the vendored types, and since
# 0.29 an option it builds itself needs the type descriptor Typer would otherwise resolve from an annotation.
from typer._click import Context, Parameter
from typer._coercion import bool_flag_type_descriptor
from typer.core import TyperCommand, TyperOption
from typer.models import CommandFunctionType

from image_design import lib
from image_design.adapters import mcp as mcp_adapter
from image_design.core.skill import DISTRIBUTION
from image_design.schemas import (
    DEFAULT_CHATGPT_REASONING_EFFORT,
    DEFAULT_REASONING_EFFORT,
    NOT_GIVEN,
    AgentProvider,
    ImageDesignError,
    ImageEvent,
    ImageProvider,
    ImageResult,
    ImageSummary,
    Mark,
    NotGiven,
    OpenAIImageBackground,
    OpenAIImageComplexity,
    OpenAIImageQuality,
    ReasoningEffort,
)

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


app = SmartToolTyper(
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,
    # `-h` is the terse summary and `--help` is the skill, at both scopes. On the root, the callback's parameter
    # claims `--help` and Click drops a help option name a parameter already took, which leaves the generated
    # summary on `-h`; on a capability, CapabilityCommand splits the two itself.
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _print_skill(value: bool) -> None:
    """Answer the root `--help` with the skill the library composes, leaving `-h` to Typer."""
    if value:
        typer.echo(lib.skill())
        raise typer.Exit()


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"{DISTRIBUTION} {lib.version()}")
        raise typer.Exit()


@app.callback()
def cli(
    version: Annotated[
        bool,
        typer.Option("--version", "-V", is_eager=True, callback=_print_version, help="Print the version and exit."),
    ] = False,
    help: Annotated[
        bool,
        typer.Option(
            "--help", is_eager=True, callback=_print_skill, help="This tool's skill, for an agent driving it."
        ),
    ] = False,
) -> None:
    """Image creation and editing workspace"""


@app.command()
def generate_openai_image(
    prompt: Annotated[str, typer.Argument(help="What to make, or what to change.", show_default=False)],
    name: Annotated[
        str,
        typer.Option(
            "--name", help="The image's path in .image-design, such as concepts/cactus.png; one that exists is edited."
        ),
    ],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    references: Annotated[
        list[Path] | None, typer.Option("--reference", help="Another image to send with the prompt; repeatable.")
    ] = None,
    marks: Annotated[
        Path | None,
        typer.Option("--marks", help="A JSON file with a list of marks to draw over the image being edited."),
    ] = None,
    mask: Annotated[
        Path | None,
        typer.Option("--mask", help="An image the image's size, transparent where the model may make changes."),
    ] = None,
    version: Annotated[
        str | None, typer.Option("--version", help="The version to edit; the one in the image's file when omitted.")
    ] = None,
    frame: Annotated[
        int | None,
        typer.Option("--frame", min=0, help="When editing an animation, the frame to send; the first when omitted."),
    ] = None,
    model: Annotated[
        str | None, typer.Option("--model", help="gpt-image-2.6-sunburst when omitted, or gpt-image-2.6-flare.")
    ] = None,
    size: Annotated[
        str | None,
        typer.Option(
            "--size", metavar="WIDTHxHEIGHT", help="The API's default when omitted, and the image's own for an edit."
        ),
    ] = None,
    quality: Annotated[OpenAIImageQuality | None, typer.Option("--quality")] = None,
    complexity: Annotated[OpenAIImageComplexity | None, typer.Option("--complexity")] = None,
    background: Annotated[OpenAIImageBackground | None, typer.Option("--background")] = None,
    compression: Annotated[
        int | None, typer.Option("--compression", min=0, max=100, help="For a .jpg or .webp.")
    ] = None,
    frames: Annotated[int | None, typer.Option("--frames", min=2, max=16, help="For a .gif.")] = None,
    frame_ms: Annotated[
        int | None, typer.Option("--frame-ms", min=20, max=2000, help="For a .gif, how long each frame shows.")
    ] = None,
    previews: Annotated[
        int, typer.Option("--previews", min=0, max=3, help="In-progress images to receive before the final one.")
    ] = 0,
    timeout_seconds: Annotated[int, typer.Option("--timeout-seconds", min=1)] = 600,
    origin: Annotated[str | None, typer.Option("--origin", help="Who asked, such as app.")] = None,
    detach: Annotated[
        bool, typer.Option("--detach", help="Leave the run going in a process of its own once it is sent.")
    ] = False,
    draft: Annotated[bool, typer.Option("--draft", help=DRAFT_HELP)] = False,
    json: Annotated[bool, typer.Option("--json", help="Print each event as a line of JSON instead.")] = False,
) -> None:
    """Create or edit an image with an OpenAI image model. Model-backed, and needs an OpenAI API key.

    Prints the path of each image made, or of the draft, with progress on stderr. Exits 0 when the run is done.
    """
    code = asyncio.run(
        _follow(
            lib.generate_openai_image(
                prompt=prompt,
                name=name,
                workspace=workspace,
                references=references,
                marks=_marks(marks),
                mask=mask,
                version=version,
                frame=frame,
                model=model,
                size=_size(size),
                quality=quality,
                complexity=complexity,
                background=background,
                compression=compression,
                frames=frames,
                frame_ms=frame_ms,
                previews=previews,
                timeout_seconds=timeout_seconds,
                origin=origin,
                detach=detach,
                draft=draft,
            ),
            detach,
            json,
        )
    )
    raise typer.Exit(code)


@app.command()
def generate_chatgpt_image(
    prompt: Annotated[str, typer.Argument(help="What to make, or what to change.", show_default=False)],
    name: Annotated[
        str,
        typer.Option(
            "--name", help="The image's path in .image-design, such as concepts/cactus.png; one that exists is edited."
        ),
    ],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    references: Annotated[
        list[Path] | None, typer.Option("--reference", help="Another image to send with the prompt; repeatable.")
    ] = None,
    marks: Annotated[
        Path | None,
        typer.Option("--marks", help="A JSON file with a list of marks to draw on a copy of the image being edited."),
    ] = None,
    version: Annotated[
        str | None, typer.Option("--version", help="The version to edit; the one in the image's file when omitted.")
    ] = None,
    transparent: Annotated[bool, typer.Option("--transparent", help="Ask for a transparent background.")] = False,
    model: Annotated[
        str | None, typer.Option("--model", help="The Codex model that passes the request on, not the image model.")
    ] = None,
    reasoning_effort: Annotated[
        ReasoningEffort, typer.Option("--reasoning-effort", help="That model's reasoning effort.")
    ] = DEFAULT_CHATGPT_REASONING_EFFORT,
    timeout_seconds: Annotated[int, typer.Option("--timeout-seconds", min=1)] = 600,
    origin: Annotated[str | None, typer.Option("--origin", help="Who asked, such as app.")] = None,
    detach: Annotated[
        bool, typer.Option("--detach", help="Leave the run going in a process of its own once it is sent.")
    ] = False,
    draft: Annotated[bool, typer.Option("--draft", help=DRAFT_HELP)] = False,
    json: Annotated[bool, typer.Option("--json", help="Print each event as a line of JSON instead.")] = False,
) -> None:
    """Create or edit an image with the image generation built into Codex. Agentic, on Codex's ChatGPT plan.

    Prints the path of the image made, or of the draft, with progress on stderr. Exits 0 when the run is done.
    """
    code = asyncio.run(
        _follow(
            lib.generate_chatgpt_image(
                prompt=prompt,
                name=name,
                workspace=workspace,
                references=references,
                marks=_marks(marks),
                version=version,
                transparent=transparent,
                model=model,
                reasoning_effort=reasoning_effort,
                timeout_seconds=timeout_seconds,
                origin=origin,
                detach=detach,
                draft=draft,
            ),
            detach,
            json,
        )
    )
    raise typer.Exit(code)


@app.command()
def generate_elevenlabs_image(
    prompt: Annotated[str, typer.Argument(help="What to make, or what to change.", show_default=False)],
    name: Annotated[
        str,
        typer.Option(
            "--name", help="The image's path in .image-design, such as concepts/cactus.png; one that exists is edited."
        ),
    ],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    references: Annotated[
        list[Path] | None, typer.Option("--reference", help="Another image to send with the prompt; repeatable.")
    ] = None,
    marks: Annotated[
        Path | None,
        typer.Option("--marks", help="A JSON file with a list of marks to draw on a copy of the image being edited."),
    ] = None,
    version: Annotated[
        str | None, typer.Option("--version", help="The version to edit; the one in the image's file when omitted.")
    ] = None,
    frame: Annotated[
        int | None,
        typer.Option("--frame", min=0, help="When editing an animation, the frame to send; the first when omitted."),
    ] = None,
    model: Annotated[
        str | None, typer.Option("--model", help="See image-design list-image-methods, which has what each takes.")
    ] = None,
    aspect_ratio: Annotated[
        str | None, typer.Option("--aspect-ratio", metavar="W:H", help="An edit keeps the image's when omitted.")
    ] = None,
    resolution: Annotated[
        str | None, typer.Option("--resolution", metavar="1K|2K|4K|8K", help="An edit keeps the image's when omitted.")
    ] = None,
    size: Annotated[
        str | None,
        typer.Option(
            "--size", metavar="WIDTHxHEIGHT", help="An exact size in place of an aspect ratio and a resolution."
        ),
    ] = None,
    quality: Annotated[str | None, typer.Option("--quality")] = None,
    background: Annotated[str | None, typer.Option("--background")] = None,
    thinking_level: Annotated[str | None, typer.Option("--thinking-level")] = None,
    frames: Annotated[int | None, typer.Option("--frames", help="For a .gif.")] = None,
    frame_ms: Annotated[
        int | None, typer.Option("--frame-ms", min=20, max=2000, help="For a .gif, how long each frame shows.")
    ] = None,
    new_flow: Annotated[
        bool, typer.Option("--new-flow", help="Make a new flow in ElevenLabs for the workspace's images from now on.")
    ] = False,
    timeout_seconds: Annotated[int, typer.Option("--timeout-seconds", min=1)] = 600,
    origin: Annotated[str | None, typer.Option("--origin", help="Who asked, such as app.")] = None,
    detach: Annotated[
        bool, typer.Option("--detach", help="Leave the run going in a process of its own once it is sent.")
    ] = False,
    draft: Annotated[bool, typer.Option("--draft", help=DRAFT_HELP)] = False,
    json: Annotated[bool, typer.Option("--json", help="Print each event as a line of JSON instead.")] = False,
) -> None:
    """Create or edit an image with an image model ElevenLabs serves. Model-backed, on an ElevenLabs account's credits.

    Prints the path of the image made, or of the draft, with progress on stderr. Exits 0 when the run is done.
    """
    code = asyncio.run(
        _follow(
            lib.generate_elevenlabs_image(
                prompt=prompt,
                name=name,
                workspace=workspace,
                references=references,
                marks=_marks(marks),
                version=version,
                frame=frame,
                model=model,
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                size=_size(size),
                quality=quality,
                background=background,
                thinking_level=thinking_level,
                frames=frames,
                frame_ms=frame_ms,
                new_flow=new_flow,
                timeout_seconds=timeout_seconds,
                origin=origin,
                detach=detach,
                draft=draft,
            ),
            detach,
            json,
        )
    )
    raise typer.Exit(code)


@app.command()
def design_image(
    prompt: Annotated[str, typer.Argument(help="What you want, for the agent.", show_default=False)],
    name: Annotated[
        str,
        typer.Option(
            "--name", help="The image's path in .image-design, such as concepts/cactus.png; one that exists is edited."
        ),
    ],
    workspace: Annotated[
        Path | None,
        typer.Option(
            "--workspace",
            help="The project's top-level directory, where the agent runs and whose .image-design holds the images; "
            "here when omitted.",
        ),
    ] = None,
    references: Annotated[
        list[Path] | None, typer.Option("--reference", help="An image that goes with the request; repeatable.")
    ] = None,
    marks: Annotated[
        Path | None, typer.Option("--marks", help="A JSON file with a list of marks drawn on the image.")
    ] = None,
    mask: Annotated[
        Path | None, typer.Option("--mask", help="An image the image's size, transparent where changes may go.")
    ] = None,
    version: Annotated[
        str | None, typer.Option("--version", help="The version the request is about; the image's file when omitted.")
    ] = None,
    frame: Annotated[
        int | None, typer.Option("--frame", min=0, help="For an animation, the frame it is about.")
    ] = None,
    resume_session: Annotated[
        str,
        typer.Option(
            "--resume-session", metavar="true|false|ID", help="Go on in the image's agent's last session, or this one."
        ),
    ] = "false",
    image_provider: Annotated[
        ImageProvider | None, typer.Option("--image-provider", help="Where the agent makes its images.")
    ] = None,
    image_model: Annotated[
        str | None,
        typer.Option("--image-model", help="The image model it makes them with; see image-design list-image-methods."),
    ] = None,
    size: Annotated[
        str | None,
        typer.Option("--size", metavar="WIDTHxHEIGHT", help="The size the agent passes to its calls."),
    ] = None,
    quality: Annotated[
        OpenAIImageQuality | None, typer.Option("--quality", help="The quality the agent passes to its calls.")
    ] = None,
    complexity: Annotated[
        OpenAIImageComplexity | None,
        typer.Option("--complexity", help="The complexity the agent passes to its calls."),
    ] = None,
    background: Annotated[
        OpenAIImageBackground | None,
        typer.Option("--background", help="The background the agent passes to its calls."),
    ] = None,
    aspect_ratio: Annotated[
        str | None,
        typer.Option("--aspect-ratio", metavar="W:H", help="The aspect ratio the agent passes to its calls."),
    ] = None,
    resolution: Annotated[
        str | None,
        typer.Option("--resolution", metavar="1K|2K|4K|8K", help="The resolution the agent passes to its calls."),
    ] = None,
    thinking_level: Annotated[
        str | None,
        typer.Option("--thinking-level", help="The thinking level the agent passes to its calls."),
    ] = None,
    agent_provider: Annotated[AgentProvider | None, typer.Option("--agent-provider")] = None,
    model: Annotated[str | None, typer.Option("--model", help="See image-design list-intelligence-models.")] = None,
    reasoning_effort: Annotated[
        ReasoningEffort, typer.Option("--reasoning-effort", help="The model's reasoning effort.")
    ] = DEFAULT_REASONING_EFFORT,
    timeout_seconds: Annotated[
        str, typer.Option("--timeout-seconds", metavar="N|none", help="How long the agent may work.")
    ] = "none",
    origin: Annotated[str | None, typer.Option("--origin", help="Who asked, such as app.")] = None,
    detach: Annotated[
        bool, typer.Option("--detach", help="Leave the agent going in a process of its own once it starts.")
    ] = False,
    json: Annotated[bool, typer.Option("--json", help="Print each event as a line of JSON instead.")] = False,
) -> None:
    """Create or edit an image with an agent that writes the image calls and makes them. Agentic.

    Prints what the agent said last and the image's path, with its progress on stderr. Exits 0 when the run is done.
    """
    code = asyncio.run(
        _follow_agent(
            lib.design_image(
                prompt=prompt,
                name=name,
                workspace=workspace,
                references=references,
                marks=_marks(marks),
                mask=mask,
                version=version,
                frame=frame,
                resume_session=_resume_session(resume_session),
                image_provider=image_provider,
                image_model=image_model,
                size=_size(size),
                quality=quality,
                complexity=complexity,
                background=background,
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                thinking_level=thinking_level,
                agent_provider=agent_provider,
                model=model,
                reasoning_effort=reasoning_effort,
                timeout_seconds=_limit(timeout_seconds, "--timeout-seconds"),
                origin=origin,
                detach=detach,
            ),
            detach,
            json,
        )
    )
    raise typer.Exit(code)


@app.command()
def steer_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    message: Annotated[str, typer.Option("--message", help="What the agent should do.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    origin: Annotated[str | None, typer.Option("--origin", help="Who asked, such as app.")] = None,
    references: Annotated[
        list[Path] | None, typer.Option("--reference", help="An image to show the agent with it; repeatable.")
    ] = None,
    marks: Annotated[
        Path | None, typer.Option("--marks", help="A JSON file with a list of marks to draw on the image.")
    ] = None,
) -> None:
    """Send a message to the agent working on an image while it works. Deterministic."""
    lib.steer_image(
        name=name,
        message=message,
        workspace=workspace,
        origin=origin,
        references=references,
        marks=_marks(marks),
    )


@app.command()
def draw_svg_image(
    prompt: Annotated[str, typer.Argument(help="What to draw, or what to change.", show_default=False)],
    name: Annotated[
        str,
        typer.Option("--name", help="The image's path in .image-design, such as logo.svg; one that exists is edited."),
    ],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    references: Annotated[
        list[Path] | None, typer.Option("--reference", help="An image to show the agent with the prompt; repeatable.")
    ] = None,
    marks: Annotated[
        Path | None,
        typer.Option("--marks", help="A JSON file with a list of marks to draw on the render the agent is shown."),
    ] = None,
    canvas: Annotated[
        str | None,
        typer.Option("--canvas", metavar="WIDTHxHEIGHT", help="512x512 for a new drawing; an edit keeps its own."),
    ] = None,
    max_bytes: Annotated[
        str | None, typer.Option("--max-bytes", metavar="N|none", help="The largest the SVG file may be.")
    ] = None,
    resume_session: Annotated[
        str,
        typer.Option(
            "--resume-session", metavar="true|false|ID", help="Go on in the image's last agent session, or this one."
        ),
    ] = "false",
    agent_provider: Annotated[AgentProvider | None, typer.Option("--agent-provider")] = None,
    model: Annotated[str | None, typer.Option("--model", help="See image-design list-intelligence-models.")] = None,
    reasoning_effort: Annotated[
        ReasoningEffort, typer.Option("--reasoning-effort", help="The model's reasoning effort.")
    ] = DEFAULT_REASONING_EFFORT,
    timeout_seconds: Annotated[
        str, typer.Option("--timeout-seconds", metavar="N|none", help="How long the agent may work.")
    ] = "600",
    origin: Annotated[str | None, typer.Option("--origin", help="Who asked, such as app.")] = None,
    detach: Annotated[
        bool, typer.Option("--detach", help="Leave the agent going in a process of its own once it starts.")
    ] = False,
    json: Annotated[bool, typer.Option("--json", help="Print each event as a line of JSON instead.")] = False,
) -> None:
    """Create or edit an SVG image with an agent that draws it with code. Agentic.

    Prints the path of the image drawn, with the agent's progress on stderr. Exits 0 when the run is done.
    """
    code = asyncio.run(
        _follow(
            lib.draw_svg_image(
                prompt=prompt,
                name=name,
                workspace=workspace,
                references=references,
                marks=_marks(marks),
                canvas=_canvas(canvas),
                max_bytes=_budget(max_bytes, "--max-bytes"),
                resume_session=_resume_session(resume_session),
                agent_provider=agent_provider,
                model=model,
                reasoning_effort=reasoning_effort,
                timeout_seconds=_limit(timeout_seconds, "--timeout-seconds"),
                origin=origin,
                detach=detach,
            ),
            detach,
            json,
        )
    )
    raise typer.Exit(code)


@app.command()
def steer_svg_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    message: Annotated[str, typer.Option("--message", help="What the agent should change.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    origin: Annotated[str | None, typer.Option("--origin", help="Who asked, such as app.")] = None,
    references: Annotated[
        list[Path] | None, typer.Option("--reference", help="An image to show the agent with it; repeatable.")
    ] = None,
    marks: Annotated[
        Path | None,
        typer.Option("--marks", help="A JSON file with a list of marks to draw on the agent's latest render."),
    ] = None,
) -> None:
    """Send a message to the agent drawing an SVG image while it works. Deterministic."""
    lib.steer_svg_image(
        name=name,
        message=message,
        workspace=workspace,
        origin=origin,
        references=references,
        marks=_marks(marks),
    )


@app.command()
def check_svg_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Measure an SVG image against its budgets. Deterministic."""
    check = lib.check_svg_image(name=name, workspace=workspace)
    typer.echo(check.model_dump_json(indent=2) if json else check.describe())


@app.command()
def export_svg_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    output: Annotated[Path, typer.Option("--output", help="The file to write: a .png, .jpg, or .webp.")],
    scale: Annotated[float, typer.Option("--scale", help="Times the canvas size.")] = 1,
    version: Annotated[
        str | None, typer.Option("--version", help="The version to render; the one in the image's file when omitted.")
    ] = None,
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
) -> None:
    """Render an SVG image to a raster file. Deterministic."""
    written = lib.export_svg_image(name=name, output=output, scale=scale, version=version, workspace=workspace)
    typer.echo(_shown(written))


@app.command()
def list_images(
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Every image in the workspace, with its versions and how its last run went. Deterministic."""
    listing = lib.list_images(workspace=workspace)
    if json:
        typer.echo(listing.model_dump_json(indent=2))
        return
    if not listing.images:
        typer.echo(f"There are no images in {_shown(listing.directory)}.")
    for summary in listing.images:
        facts = [fact for fact in (_dimensions(summary), _holds(summary), summary.status) if fact]
        typer.echo(f"- {summary.name}: {', '.join(facts)}")
    # A folder with an image in it shows in that image's name.
    for folder in listing.folders:
        if not any(summary.name.startswith(f"{folder}/") for summary in listing.images):
            typer.echo(f"- {folder}/: no images")
    if any(summary.versions and summary.modified is None for summary in listing.images):
        typer.echo("An image has no file. If it was moved outside the tool, find it with: image-design relink-images")
    if (credits := listing.credits) is not None:
        resets = f" They start over on {credits.resets:%Y-%m-%d}." if credits.resets is not None else ""
        typer.echo(f"ElevenLabs, before the last image: {credits.used:,} of {credits.limit:,} credits used.{resets}")
    for problem in listing.unreadable:
        typer.echo(f"Left out: {problem}", err=True)


@app.command()
def view_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    version: Annotated[
        str | None,
        typer.Option("--version", help="The version to view frame by frame; the one in the image's file when omitted."),
    ] = None,
    frames_output: Annotated[
        Path | None,
        typer.Option("--frames-output", help="A folder to write each frame to, as frame-<index>.png."),
    ] = None,
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """One image and its versions, and with --frames-output its frames as PNGs. Deterministic."""
    view = lib.view_image(name=name, version=version, frames_output=frames_output, workspace=workspace)
    if json:
        typer.echo(view.model_dump_json(indent=2))
        return
    lines = [_describe(view)]
    viewed = view.viewed
    if viewed is not None and (len(viewed.frames) > 1 or version is not None or frames_output is not None):
        for frame in viewed.frames:
            if frame.path is not None:
                frame.path = Path(_shown(frame.path))
        lines.extend(["", viewed.describe(view.name)])
    typer.echo("\n".join(lines))


@app.command()
def move_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    new_name: Annotated[str, typer.Option("--new-name", help="The path to give it, with the same extension.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    numbered: Annotated[bool, typer.Option("--numbered", help=NUMBERED_HELP)] = False,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Rename an image, or move it to another folder. Deterministic."""
    summary = lib.move_image(name=name, new_name=new_name, workspace=workspace, numbered=numbered)
    typer.echo(summary.model_dump_json(indent=2) if json else _describe(summary))


@app.command()
def copy_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    new_name: Annotated[str, typer.Option("--new-name", help="The copy's path, with the same extension.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    numbered: Annotated[bool, typer.Option("--numbered", help=NUMBERED_HELP)] = False,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Copy an image with its versions and its history. Deterministic."""
    summary = lib.copy_image(name=name, new_name=new_name, workspace=workspace, numbered=numbered)
    typer.echo(summary.model_dump_json(indent=2) if json else _describe(summary))


@app.command()
def import_image(
    path: Annotated[Path, typer.Option("--path", help="The image file to bring in, which is left as it is.")],
    name: Annotated[
        str | None,
        typer.Option(
            "--name",
            help="The image's path in .image-design, or a folder ending in a slash; the file's own name when omitted.",
        ),
    ] = None,
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    numbered: Annotated[bool, typer.Option("--numbered", help=NUMBERED_HELP)] = False,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Bring an image file into the workspace as a new image under a name of its own. Deterministic."""
    summary = lib.import_image(path=path, name=name, workspace=workspace, numbered=numbered)
    typer.echo(summary.model_dump_json(indent=2) if json else _describe(summary))


@app.command()
def import_images(
    paths: Annotated[
        list[Path],
        typer.Argument(
            help="Image files and folders of them to bring in, which are left as they are.", show_default=False
        ),
    ],
    folder: Annotated[
        str | None,
        typer.Option("--folder", help="The folder in .image-design to bring them into; the top when omitted."),
    ] = None,
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Bring image files, and folders of them, into the workspace as new images. Deterministic.

    Prints the path of each image brought in, and what was left out and why on stderr. Exits 1 when nothing came in.
    """
    imports = lib.import_images(paths=paths, folder=folder, workspace=workspace)
    if json:
        typer.echo(imports.model_dump_json(indent=2))
    else:
        for image in imports.images:
            typer.echo(_shown(image.path))
        for refusal in imports.refused:
            typer.echo(f"Left out {refusal.name}: {refusal.message}", err=True)
    if not imports.images and not imports.folders:
        raise typer.Exit(1)


@app.command()
def add_image_version(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    path: Annotated[
        Path | None, typer.Option("--path", help="The file to keep as its next version, in the image's format.")
    ] = None,
    drafts: Annotated[
        list[str] | None,
        typer.Option(
            "--draft",
            help="A draft on the image, by its run id: alone, the one to keep; with --path, one the file was made "
            "from. Repeatable.",
        ),
    ] = None,
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Keep a file, such as a crop or a merge a script made, or a draft, as the next version of an image.
    Deterministic."""
    summary = lib.add_image_version(name=name, path=path, workspace=workspace, drafts=drafts)
    typer.echo(summary.model_dump_json(indent=2) if json else _describe(summary))


@app.command()
def delete_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
) -> None:
    """Delete an image's file and everything kept for it. Deterministic."""
    lib.delete_image(name=name, workspace=workspace)


@app.command()
def create_folder(
    name: Annotated[str, typer.Option("--name", help="The folder's path in .image-design.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    numbered: Annotated[bool, typer.Option("--numbered", help=NUMBERED_HELP)] = False,
) -> None:
    """Make a folder for images. Deterministic."""
    made = lib.create_folder(name=name, workspace=workspace, numbered=numbered)
    typer.echo(made)


@app.command()
def move_folder(
    name: Annotated[str, typer.Option("--name", help="The folder's path in .image-design.")],
    new_name: Annotated[str, typer.Option("--new-name", help="The path to give it.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    numbered: Annotated[bool, typer.Option("--numbered", help=NUMBERED_HELP)] = False,
) -> None:
    """Rename a folder, or move it into another, with everything in it. Deterministic."""
    moved = lib.move_folder(name=name, new_name=new_name, workspace=workspace, numbered=numbered)
    typer.echo(moved)


@app.command()
def delete_folder(
    name: Annotated[str, typer.Option("--name", help="The folder's path in .image-design.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
) -> None:
    """Delete a folder and the images in it. Deterministic."""
    left = lib.delete_folder(name=name, workspace=workspace)
    if left:
        typer.echo(f"Deleted the images in {name}. It still holds what the tool does not delete: {', '.join(left)}")


@app.command()
def relink_images(
    likely: Annotated[
        list[str] | None,
        typer.Option("--likely", help="An image to relink to its likely file as well; repeat for each."),
    ] = None,
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Find the images whose files were moved outside the tool, and keep each where its file is. Deterministic."""
    relinking = lib.relink_images(likely=likely, workspace=workspace)
    typer.echo(relinking.model_dump_json(indent=2) if json else relinking.describe())


@app.command()
def list_image_methods(
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """The ways of making an image, whether each is set up here, and what each takes. Deterministic."""
    methods = lib.list_image_methods()
    typer.echo(methods.model_dump_json(indent=2) if json else methods.describe())


@app.command()
def restore_image_version(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    version: Annotated[str, typer.Option("--version", help="The version to put back, such as v1.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Put an earlier version of an image back in its file. Deterministic."""
    summary = lib.restore_image_version(name=name, version=version, workspace=workspace)
    typer.echo(summary.model_dump_json(indent=2) if json else _describe(summary))


@app.command()
def cancel_image(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
) -> None:
    """Stop the run working on an image. Deterministic."""
    lib.cancel_image(name=name, workspace=workspace)


@app.command()
def read_image_activity(
    name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
    workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    after: Annotated[
        str | None, typer.Option("--after", help="The cursor an earlier call printed, to read only what came since.")
    ] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """The history of an image: each request, what its agent did, and how each run ended. Deterministic."""
    activity = lib.read_image_activity(name=name, workspace=workspace, after=after)
    if json:
        typer.echo(activity.model_dump_json(indent=2))
        return
    for event in activity.events:
        if event.text:
            kind = event.data.get("kind", event.kind) if event.kind == "agent" else event.kind
            typer.echo(f"{event.time:%Y-%m-%d %H:%M:%S} {kind}: {event.text}")
    if activity.cursor is None:
        typer.echo(f"{activity.name} has had no run.")
    else:
        typer.echo(f"Status: {activity.status}. To read only what comes next, pass --after {activity.cursor}")


@app.command("app")
def app_(
    port: Annotated[int | None, typer.Option(help="The port to bind; a free one is chosen when omitted.")] = None,
    workspace: Annotated[
        Path | None,
        typer.Option(
            "--workspace",
            help="The project's top-level directory, whose images the app shows; the one opened last when omitted.",
        ),
    ] = None,
    name: Annotated[
        str | None, typer.Option("--name", help="An image to open on, by its path in .image-design.")
    ] = None,
) -> None:
    """Serve the app in a browser page on this machine and print its URL.

    The person picks the workspace in it, and it opens on the one opened last. Keeps serving until Ctrl+C. Exits 1
    with the cause and remedy when the port is held.
    """
    app_server = lib.app_server(workspace=workspace)
    if name is not None:
        if app_server.workspace is None:
            raise ImageDesignError(
                f"There is no workspace to open {name} in, since none was opened in the app before. Pass --workspace "
                "with the project's top-level directory.",
                "no-workspace",
            )
        app_server.show(name)
    typer.echo(app_server.open(port).url)
    with contextlib.suppress(KeyboardInterrupt):
        while True:
            time.sleep(1)
    app_server.close()


@app.command()
def mcp(
    workspace: Annotated[
        Path | None,
        typer.Option(
            "--workspace", help="The project's top-level directory, whose images the app shows; here when omitted."
        ),
    ] = None,
) -> None:
    """Serve the app's MCP server on stdio, with the app as an MCP App.

    For MCP clients that launch the server themselves. Reads and writes MCP messages on stdin and stdout until the
    client disconnects; prints nothing else to stdout.
    """
    mcp_adapter.run_stdio(workspace)


@app.command()
def config(
    design_image_models: Annotated[
        str | None,
        typer.Option(
            "--design-image-models",
            metavar="PROVIDER/MODEL,PROVIDER/MODEL",
            help="The image models design-image picks from, in order, when given none; '' for the tool's own order.",
        ),
    ] = None,
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """Show your defaults for the tool, the same in every workspace, or change those given. Deterministic."""
    if design_image_models is None:
        kept = lib.read_config()
    else:
        kept = lib.update_config(
            design_image_models=[model.strip() for model in design_image_models.split(",") if model.strip()]
        )
    if json:
        typer.echo(kept.model_dump_json(indent=2))
        return
    typer.echo(f"Kept in {lib.config_path()}")
    models = ", ".join(str(choice) for choice in kept.design_image_models)
    typer.echo(f"- design_image_models: {models or "none, so the tool's own order"}")


@app.command()
def manifest() -> None:
    """Print the tool's manifest as JSON."""
    typer.echo(lib.load_manifest().model_dump_json(indent=2))


@app.command()
def list_intelligence_models(
    json: Annotated[
        bool, typer.Option("--json", help="Print the listing as JSON instead of one model per line.")
    ] = False,
) -> None:
    """List the AI models and reasoning efforts to pick from for agentic capabilities."""
    if json:
        typer.echo(lib.list_intelligence_models(structured=True).model_dump_json(indent=2))
    else:
        typer.echo(lib.list_intelligence_models())


@app.command()
def list_image_providers(
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """The image providers, and whether an image can be made at each from here. Deterministic."""
    providers = lib.list_image_providers()
    typer.echo(providers.model_dump_json(indent=2) if json else providers.describe())


@app.command()
def sign_in_image_provider(
    image_provider: Annotated[ImageProvider, typer.Option("--image-provider")] = "elevenlabs",
    agent_provider: Annotated[
        AgentProvider | None,
        typer.Option(
            "--agent-provider", help="Which agent provider keeps the sign-in; the first installed if omitted."
        ),
    ] = None,
) -> None:
    """Sign in to ElevenLabs in a browser, once for every workspace. Deterministic. For a person at a terminal."""
    provider = lib.sign_in_image_provider(image_provider=image_provider, agent_provider=agent_provider)
    typer.echo(f"{provider} is signed in to {image_provider}.")


@app.command()
def list_agent_providers(
    json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
) -> None:
    """The agent providers agentic capabilities run through, whether each is installed and signed in, and how.
    Deterministic."""
    providers = lib.list_agent_providers()
    typer.echo(providers.model_dump_json(indent=2) if json else providers.describe())


async def _follow(starting: Coroutine[Any, Any, lib.ImageRun], detach: bool, as_json: bool) -> int:
    """Follow a run to its end, and the exit code its end calls for."""
    run = await starting
    if detach:
        # The run goes on in its own process, so its start is all there is to print.
        _print_event(await anext(run.events()), as_json)
        return 0
    with lib.stopped_by_signals(run):
        async for event in run.events():
            _print_event(event, as_json)
        result = await run.result()
    if not as_json:
        for path in _made(result):
            typer.echo(_shown(path))
    return 0 if result.status == "done" else 1


async def _follow_agent(starting: Coroutine[Any, Any, lib.DesignRun], detach: bool, as_json: bool) -> int:
    """Follow an image's agent to its end, and print what it said last and the image's path."""
    run = await starting
    if detach:
        _print_event(await anext(run.events()), as_json)
        return 0
    said = ""
    with lib.stopped_by_signals(run):
        async for event in run.events():
            _print_event(event, as_json)
            if event.kind == "agent" and event.data.get("kind") == "message":
                said = event.text
        result = await run.result()
    if not as_json:
        if said:
            typer.echo(said)
        if result.path.is_file():
            typer.echo(_shown(result.path))
    return 0 if result.status == "done" else 1


def _print_event(event: ImageEvent, as_json: bool) -> None:
    if as_json:
        # ASCII-escaped JSON is UTF-8 on any console encoding, and echo writes the line in one call and flushes it.
        typer.echo(json_module.dumps(event.model_dump(mode="json")))
    elif event.text:
        typer.echo(event.text, err=True)


def _made(result: ImageResult) -> list[Path]:
    """The image's file for the first image a run made, and the version's own file for each after it, or a draft's
    file."""
    if result.draft is not None:
        return [result.draft]
    if not result.versions:
        return []
    return [result.path, *(version.file for version in result.versions[1:])]


def _shown(path: Path) -> str:
    """A path relative to the working directory when it is inside it, as a person would type it."""
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def _describe(summary: ImageSummary) -> str:
    if not summary.versions:
        facts = [fact for fact in (_holds(summary), _dimensions(summary)) if fact]
        return f"{_shown(summary.path)} {', '.join(facts)}."
    lines = [f"{_shown(summary.path)} {_holds(summary)}.", ""]
    for version in summary.versions:
        current = " (in the file)" if version.id == summary.current else ""
        frames = f", {version.frames} frames" if version.frames > 1 else ""
        lines.append(f"- {version.id}{current}: {version.width}x{version.height}{frames}, {version.method}")
    return "\n".join(lines)


def _holds(summary: ImageSummary) -> str:
    """Which version is in the image's file, as far as the tool knows."""
    if summary.modified is None:
        return "has no file"
    if summary.current is not None:
        return f"holds {summary.current}"
    return "was changed by hand" if summary.versions else "has no versions yet"


def _dimensions(summary: ImageSummary) -> str:
    if summary.width is None or summary.height is None:
        return ""
    frames = f", {summary.frames} frames" if summary.frames is not None and summary.frames > 1 else ""
    return f"{summary.width}x{summary.height}{frames}"


def _marks(path: Path | None) -> list[Mark] | None:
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


def _size(typed: str | None, hint: str = "--size") -> tuple[int, int] | None:
    """A size as typed: WIDTHxHEIGHT."""
    if typed is None:
        return None
    match = re.fullmatch(r"(\d+)x(\d+)", typed.strip().lower())
    if match is None:
        raise typer.BadParameter(f"{typed!r} is not WIDTHxHEIGHT, such as 1024x1024.", param_hint=hint)
    return int(match[1]), int(match[2])


def _canvas(typed: str | None) -> tuple[int, int] | NotGiven:
    """A canvas as typed, or NOT_GIVEN when left out, so an edit keeps its own."""
    size = _size(typed, "--canvas")
    return NOT_GIVEN if size is None else size


def _budget(typed: str | None, hint: str) -> int | NotGiven | None:
    """A budget as typed: a number, or `none` for no limit; NOT_GIVEN when left out, so an edit keeps its own."""
    if typed is None:
        return NOT_GIVEN
    if typed.strip().lower() == "none":
        return None
    if not typed.strip().isdigit():
        raise typer.BadParameter(f"{typed!r} is not a number or none.", param_hint=hint)
    return int(typed)


def _limit(typed: str, hint: str) -> int | None:
    """A limit as typed: a number, or `none` for no limit."""
    limit = _budget(typed, hint)
    return None if isinstance(limit, NotGiven) else limit


def _resume_session(typed: str) -> bool | str:
    """`true`, `false`, or a session ID, as typed."""
    lowered = typed.strip().lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    return typed.strip()


def main() -> int:
    # A pipe on Windows defaults to the ANSI code page, which cannot encode much of what an agent writes.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    try:
        app()
    except ImageDesignError as error:
        typer.echo(error, err=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
