"""Image generation and image-design agent commands."""

import asyncio
from pathlib import Path
from typing import Annotated

import typer

from image_design import lib
from image_design.commands.common import (
    DRAFT_HELP,
    WORKSPACE_HELP,
    SmartToolTyper,
    follow,
    follow_agent,
    parse_limit,
    parse_marks,
    parse_resume_session,
    parse_size,
)
from image_design.schemas import (
    DEFAULT_CHATGPT_REASONING_EFFORT,
    DEFAULT_REASONING_EFFORT,
    AgentProvider,
    ImageProvider,
    OpenAIImageBackground,
    OpenAIImageComplexity,
    OpenAIImageQuality,
    ReasoningEffort,
)


def register(app: SmartToolTyper) -> None:
    @app.command()
    def generate_openai_image(
        prompt: Annotated[str, typer.Argument(help="What to make, or what to change.", show_default=False)],
        name: Annotated[
            str,
            typer.Option(
                "--name",
                help="The image's path in .image-design, such as concepts/cactus.png; one that exists is edited.",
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
            typer.Option(
                "--frame", min=0, help="When editing an animation, the frame to send; the first when omitted."
            ),
        ] = None,
        model: Annotated[
            str | None, typer.Option("--model", help="gpt-image-2.6-sunburst when omitted, or gpt-image-2.6-flare.")
        ] = None,
        size: Annotated[
            str | None,
            typer.Option(
                "--size",
                metavar="WIDTHxHEIGHT",
                help="The API's default when omitted, and the image's own for an edit.",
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
            follow(
                lib.generate_openai_image(
                    prompt=prompt,
                    name=name,
                    workspace=workspace,
                    references=references,
                    marks=parse_marks(marks),
                    mask=mask,
                    version=version,
                    frame=frame,
                    model=model,
                    size=parse_size(size),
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
                "--name",
                help="The image's path in .image-design, such as concepts/cactus.png; one that exists is edited.",
            ),
        ],
        workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
        references: Annotated[
            list[Path] | None, typer.Option("--reference", help="Another image to send with the prompt; repeatable.")
        ] = None,
        marks: Annotated[
            Path | None,
            typer.Option(
                "--marks", help="A JSON file with a list of marks to draw on a copy of the image being edited."
            ),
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
            follow(
                lib.generate_chatgpt_image(
                    prompt=prompt,
                    name=name,
                    workspace=workspace,
                    references=references,
                    marks=parse_marks(marks),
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
                "--name",
                help="The image's path in .image-design, such as concepts/cactus.png; one that exists is edited.",
            ),
        ],
        workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
        references: Annotated[
            list[Path] | None, typer.Option("--reference", help="Another image to send with the prompt; repeatable.")
        ] = None,
        marks: Annotated[
            Path | None,
            typer.Option(
                "--marks", help="A JSON file with a list of marks to draw on a copy of the image being edited."
            ),
        ] = None,
        version: Annotated[
            str | None, typer.Option("--version", help="The version to edit; the one in the image's file when omitted.")
        ] = None,
        frame: Annotated[
            int | None,
            typer.Option(
                "--frame", min=0, help="When editing an animation, the frame to send; the first when omitted."
            ),
        ] = None,
        model: Annotated[
            str | None, typer.Option("--model", help="See image-design list-image-methods, which has what each takes.")
        ] = None,
        aspect_ratio: Annotated[
            str | None, typer.Option("--aspect-ratio", metavar="W:H", help="An edit keeps the image's when omitted.")
        ] = None,
        resolution: Annotated[
            str | None,
            typer.Option("--resolution", metavar="1K|2K|4K|8K", help="An edit keeps the image's when omitted."),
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
            bool,
            typer.Option("--new-flow", help="Make a new flow in ElevenLabs for the workspace's images from now on."),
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
            follow(
                lib.generate_elevenlabs_image(
                    prompt=prompt,
                    name=name,
                    workspace=workspace,
                    references=references,
                    marks=parse_marks(marks),
                    version=version,
                    frame=frame,
                    model=model,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    size=parse_size(size),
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
                "--name",
                help="The image's path in .image-design, such as concepts/cactus.png; one that exists is edited.",
            ),
        ],
        workspace: Annotated[
            Path | None,
            typer.Option(
                "--workspace",
                help="The project's top-level directory, where the agent runs and whose .image-design holds the "
                "images; here when omitted.",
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
            str | None,
            typer.Option("--version", help="The version the request is about; the image's file when omitted."),
        ] = None,
        frame: Annotated[
            int | None, typer.Option("--frame", min=0, help="For an animation, the frame it is about.")
        ] = None,
        resume_session: Annotated[
            str,
            typer.Option(
                "--resume-session",
                metavar="true|false|ID",
                help="Go on in the image's agent's last session, or this one.",
            ),
        ] = "false",
        image_provider: Annotated[
            ImageProvider | None, typer.Option("--image-provider", help="Where the agent makes its images.")
        ] = None,
        image_model: Annotated[
            str | None,
            typer.Option(
                "--image-model", help="The image model it makes them with; see image-design list-image-methods."
            ),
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
            follow_agent(
                lib.design_image(
                    prompt=prompt,
                    name=name,
                    workspace=workspace,
                    references=references,
                    marks=parse_marks(marks),
                    mask=mask,
                    version=version,
                    frame=frame,
                    resume_session=parse_resume_session(resume_session),
                    image_provider=image_provider,
                    image_model=image_model,
                    size=parse_size(size),
                    quality=quality,
                    complexity=complexity,
                    background=background,
                    aspect_ratio=aspect_ratio,
                    resolution=resolution,
                    thinking_level=thinking_level,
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
            marks=parse_marks(marks),
        )
