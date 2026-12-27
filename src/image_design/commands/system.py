"""App server, MCP server, config, manifest, methods, and provider commands."""

import contextlib
from pathlib import Path
import time
from typing import Annotated

import typer

from image_design import lib
from image_design.adapters import mcp as mcp_adapter
from image_design.commands.common import JSON_HELP, SmartToolTyper
from image_design.schemas import AgentProvider, ImageDesignError, ImageProvider


def register(app: SmartToolTyper) -> None:
    @app.command()
    def list_image_methods(
        json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
    ) -> None:
        """The ways of making an image, whether each is set up here, and what each takes. Deterministic."""
        methods = lib.list_image_methods()
        typer.echo(methods.model_dump_json(indent=2) if json else methods.describe())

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
                    f"There is no workspace to open {name} in, since none was opened in the app before. Pass "
                    "--workspace with the project's top-level directory.",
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
