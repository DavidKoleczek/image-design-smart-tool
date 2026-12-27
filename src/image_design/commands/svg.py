"""SVG drawing, steering, checking, and raster export commands."""

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from image_design import lib
from image_design.commands.common import (
    JSON_HELP,
    WORKSPACE_HELP,
    SmartToolTyper,
    follow,
    parse_budget,
    parse_canvas,
    parse_limit,
    parse_marks,
    parse_resume_session,
    shown,
)
from image_design.schemas import DEFAULT_REASONING_EFFORT, AgentProvider, ReasoningEffort


def register(app: SmartToolTyper) -> None:
    @app.command()
    def draw_svg_image(
        prompt: Annotated[str, typer.Argument(help="What to draw, or what to change.", show_default=False)],
        name: Annotated[
            str,
            typer.Option(
                "--name", help="The image's path in .image-design, such as logo.svg; one that exists is edited."
            ),
        ],
        workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
        references: Annotated[
            list[Path] | None,
            typer.Option("--reference", help="An image to show the agent with the prompt; repeatable."),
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
                "--resume-session",
                metavar="true|false|ID",
                help="Go on in the image's last agent session, or this one.",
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
            follow(
                lib.draw_svg_image(
                    prompt=prompt,
                    name=name,
                    workspace=workspace,
                    references=references,
                    marks=parse_marks(marks),
                    canvas=parse_canvas(canvas),
                    max_bytes=parse_budget(max_bytes, "--max-bytes"),
                    resume_session=parse_resume_session(resume_session),
                    agent_provider=agent_provider,
                    model=model,
                    reasoning_effort=reasoning_effort,
                    timeout_seconds=parse_limit(timeout_seconds, "--timeout-seconds"),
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
            marks=parse_marks(marks),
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
            str | None,
            typer.Option("--version", help="The version to render; the one in the image's file when omitted."),
        ] = None,
        workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
    ) -> None:
        """Render an SVG image to a raster file. Deterministic."""
        written = lib.export_svg_image(name=name, output=output, scale=scale, version=version, workspace=workspace)
        typer.echo(shown(written))
