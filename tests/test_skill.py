"""Smart Tool Spec conformance for the manifest, tool/capability skills, CLI help split, and packaged SKILL.md."""

from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner
import yaml

from image_design import lib
from image_design.cli import app
from image_design.core import skill as skill_module
from image_design.core.skill import CAPABILITIES
from image_design.schemas import ImageDesignError

# The tool's skill routes to the capability skills, so it stays a router rather than a manual.
MAXIMUM_BODY_LINES = 120

runner = CliRunner()


def _resource_lines(document: str) -> list[str]:
    lines = [line.strip() for line in document.splitlines()]
    start = lines.index("<skill_resources>")
    end = lines.index("</skill_resources>")
    return [line.removeprefix("<file>").removesuffix("</file>") for line in lines[start + 1 : end]]


def test_root_skill_wraps_manifest_router_resources_and_prerequisites(monkeypatch: pytest.MonkeyPatch) -> None:
    manifest = lib.load_manifest()
    document = lib.skill()
    root = skill_module.skill_directory()

    assert manifest.body
    assert len(manifest.body.splitlines()) < MAXIMUM_BODY_LINES
    assert document.startswith('<skill_content name="image-design">')
    assert document.endswith("</skill_content>")
    assert f"Version: {manifest.version}" in document
    assert manifest.body in document
    assert document.count("## Prerequisites") == 1
    for capability in CAPABILITIES:
        kind = "model-backed" if capability.model_backed else "deterministic"
        assert f"- `{capability.name}` [{kind}] -- {capability.summary}" in document
    for requirement in manifest.requires:
        assert f"`{requirement.name}`" in document
        assert requirement.install in document

    resources = _resource_lines(document)
    assert resources == skill_module.skill_resources()
    assert (root / "SMART_TOOL.md").is_file()
    for resource in resources:
        assert (root / resource).is_file()

    # Optional repository URL and empty prerequisites omit their sections cleanly.
    monkeypatch.setattr(skill_module, "repository_url", lambda: None)
    monkeypatch.setattr(skill_module, "load_manifest", lambda: manifest.model_copy(update={"requires": []}))
    minimal = skill_module.skill()
    assert "Repository:" not in minimal
    assert "## Prerequisites" not in minimal


def test_every_capability_skill_ships_its_files_and_unknown_capability_lists_known_ones() -> None:
    root = skill_module.skill_directory()
    version = lib.load_manifest().version

    for capability in CAPABILITIES:
        assert (root / capability.skill).is_file()
        for resource in capability.resources:
            assert (root / resource).is_file()
        document = lib.skill(capability.name)
        kind = "Model-backed." if capability.model_backed else "Deterministic."
        assert document.startswith(f'<skill_content name="image-design {capability.name}">')
        assert f"Version: {version}" in document
        assert kind in document
        assert document.endswith("</skill_content>")
        if not capability.resources:
            assert "<skill_resources>" not in document

    with pytest.raises(ImageDesignError) as failure:
        lib.skill("nope")
    for capability in CAPABILITIES:
        assert capability.name in str(failure.value)


def test_cli_splits_help_into_skill_and_short_help_into_terse_summary() -> None:
    root_help = runner.invoke(app, ["--help"])
    root_short = runner.invoke(app, ["-h"])
    root_bare = runner.invoke(app, [])
    assert root_help.exit_code == 0
    assert root_help.stdout.strip() == lib.skill()
    assert root_short.exit_code == 0
    assert "<skill_content" not in root_short.stdout
    assert "manifest" in root_short.stdout
    assert "<skill_content" not in root_bare.stdout

    for capability in CAPABILITIES:
        full = runner.invoke(app, [capability.name, "--help"])
        short = runner.invoke(app, [capability.name, "-h"])
        assert full.exit_code == 0
        assert full.stdout.strip() == lib.skill(capability.name)
        assert short.exit_code == 0
        assert "Usage:" in short.stdout
        assert "<skill_content" not in short.stdout


def test_cli_commands_and_options_match_the_capability_skills() -> None:
    commands = typer.main.get_group(app).commands
    assert set(commands) == {capability.name for capability in CAPABILITIES}

    for capability in CAPABILITIES:
        document = lib.skill(capability.name)
        for parameter in commands[capability.name].get_params(typer.Context(commands[capability.name])):
            names = [name for name in parameter.opts if name.startswith("-")]
            if not names:
                assert parameter.name is not None
                assert parameter.name.upper() in document
                continue
            if set(names) <= {"-h", "--help"}:
                continue
            for name in names:
                assert name in document


def test_packaged_agent_skill_carries_the_package_version() -> None:
    document = (Path(__file__).parents[1] / "skills" / "image-design" / "SKILL.md").read_text(encoding="utf-8")
    frontmatter = yaml.safe_load(document.split("---")[1])
    assert frontmatter["metadata"]["version"] == lib.version()
