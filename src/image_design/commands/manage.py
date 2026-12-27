"""Workspace image, folder, version, relink, cancel, and activity commands."""

from pathlib import Path
from typing import Annotated

import typer

from image_design import lib
from image_design.commands.common import (
    JSON_HELP,
    NUMBERED_HELP,
    WORKSPACE_HELP,
    SmartToolTyper,
    describe,
    dimensions,
    holds,
    shown,
)


def register(app: SmartToolTyper) -> None:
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
            typer.echo(f"There are no images in {shown(listing.directory)}.")
        for summary in listing.images:
            facts = [fact for fact in (dimensions(summary), holds(summary), summary.status) if fact]
            typer.echo(f"- {summary.name}: {', '.join(facts)}")
        for folder in listing.folders:
            if not any(summary.name.startswith(f"{folder}/") for summary in listing.images):
                typer.echo(f"- {folder}/: no images")
        if any(summary.versions and summary.modified is None for summary in listing.images):
            typer.echo(
                "An image has no file. If it was moved outside the tool, find it with: image-design relink-images"
            )
        if (credits := listing.credits) is not None:
            resets = f" They start over on {credits.resets:%Y-%m-%d}." if credits.resets is not None else ""
            typer.echo(
                f"ElevenLabs, before the last image: {credits.used:,} of {credits.limit:,} credits used.{resets}"
            )
        for problem in listing.unreadable:
            typer.echo(f"Left out: {problem}", err=True)

    @app.command()
    def view_image(
        name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
        version: Annotated[
            str | None,
            typer.Option(
                "--version", help="The version to view frame by frame; the one in the image's file when omitted."
            ),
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
        lines = [describe(view)]
        viewed = view.viewed
        if viewed is not None and (len(viewed.frames) > 1 or version is not None or frames_output is not None):
            for frame in viewed.frames:
                if frame.path is not None:
                    frame.path = Path(shown(frame.path))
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
        typer.echo(summary.model_dump_json(indent=2) if json else describe(summary))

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
        typer.echo(summary.model_dump_json(indent=2) if json else describe(summary))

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
        typer.echo(summary.model_dump_json(indent=2) if json else describe(summary))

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
                typer.echo(shown(image.path))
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
        typer.echo(summary.model_dump_json(indent=2) if json else describe(summary))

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
    def restore_image_version(
        name: Annotated[str, typer.Option("--name", help="The image's path in .image-design.")],
        version: Annotated[str, typer.Option("--version", help="The version to put back, such as v1.")],
        workspace: Annotated[Path | None, typer.Option("--workspace", help=WORKSPACE_HELP)] = None,
        json: Annotated[bool, typer.Option("--json", help=JSON_HELP)] = False,
    ) -> None:
        """Put an earlier version of an image back in its file. Deterministic."""
        summary = lib.restore_image_version(name=name, version=version, workspace=workspace)
        typer.echo(summary.model_dump_json(indent=2) if json else describe(summary))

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
            str | None,
            typer.Option("--after", help="The cursor an earlier call printed, to read only what came since."),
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
