"""End-to-end tests for `design_image`: agent calls, model locking, history/resume, steering, CLI, and MCP app."""

import asyncio
from collections.abc import Callable
import json
from pathlib import Path
import re
from typing import Any

from fake_design import FakeDesignAgent, edits, fake_designer, hangs, makes, says, waits_for_a_message
from fake_openai import FakeImagesAPI
from mcp import Client
from PIL import Image
import pytest
from typer.testing import CliRunner

from image_design import lib
from image_design.capabilities.design_image.agent_setup import agent_request as tooling
from image_design.cli import app
from image_design.schemas import ImageDesignError, ImageEvent, ImageModelChoice, Mark
from image_design.shared.images.calls import PARENT

runner = CliRunner()
BUD = Mark(shape="circle", points=[(0.4, 0.1), (0.6, 0.3)], note="this bud")


@pytest.fixture
def agent(
    images_api: FakeImagesAPI, monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> FakeDesignAgent:
    return fake_designer(monkeypatch, tmp_path_factory.mktemp("state"))


async def made(name: str = "cactus.png", prompt: str = "A small cactus.", **arguments: Any) -> None:
    run = await lib.generate_openai_image(prompt=prompt, name=name, origin="app", **arguments)
    assert (await run.result()).status == "done"


async def designed(agent: FakeDesignAgent, **arguments: Any) -> lib.DesignRun:
    arguments.setdefault("prompt", "Less detail: no flower buds.")
    arguments.setdefault("name", "cactus.png")
    run = await lib.design_image(**arguments)
    result = await run.result()
    assert result.status == "done", result.error
    return run


def started(events: list[ImageEvent]) -> dict[str, dict[str, Any]]:
    return {event.run_id: event.data for event in events if event.kind == "started"}


async def test_agent_creates_and_edits_images_with_tool_skills_work_dir_and_parent_attribution(
    agent: FakeDesignAgent, images_api: FakeImagesAPI, tmp_path: Path
) -> None:
    # Create a new image via the agent's first call.
    agent.behavior = edits(name="new.png", prompt="A cactus on white.")
    await designed(agent, name="new.png", prompt="A cactus.")
    assert [v.id for v in lib.view_image("new.png").versions] == ["v1"]

    # Edit an existing image, verifying tool launcher, skills, work dir, env, and parent run attribution.
    await made()
    agent.behavior = edits()
    run = await designed(agent)

    image = lib.view_image("cactus.png")
    assert [version.id for version in image.versions] == ["v1", "v2"]
    assert image.current == "v2"
    assert image.design is not None
    assert (image.design.run_id, image.design.status, image.design.session_id) == (
        run.run_id,
        "done",
        agent.runs[-1].session_id,
    )
    assert images_api.requests[-1].path.endswith("/edits")

    request = agent.runs[-1].request
    assert request.environment == {PARENT: run.run_id, **tooling.command_environment()}
    assert request.workspace is not None
    assert request.workspace.path == Path.cwd().resolve()
    assert request.writable
    assert "-m image_design.cli" in (request.path_directories[0] / "image-design").read_text(encoding="utf-8")
    skills = {path.parent.name for directory in request.skill_directories for path in directory.glob("*/SKILL.md")}
    assert skills == {*tooling.CRAFT_SKILLS, "image-design"}

    activity = started(lib.read_image_activity("cactus.png").events)
    call = image.last_run
    assert call is not None
    assert call.parent == run.run_id
    assert activity[run.run_id]["method"] == "design"
    assert activity[call.id]["parent"] == run.run_id
    work = Path(activity[run.run_id]["run_folder"]).parents[1] / "work"
    assert work.is_dir()
    assert str(work) in request.prompt

    # An explicit workspace isolates the agent and its `.image-design` directory there.
    garden = tmp_path / "garden"
    garden.mkdir()
    agent.behavior = says("Done.")
    await designed(agent, workspace=garden)
    assert agent.runs[-1].request.workspace is not None
    assert agent.runs[-1].request.workspace.path == garden
    assert lib.view_image("cactus.png", workspace=garden).design is not None


async def test_agent_uses_configured_or_explicit_image_model_and_forwards_picked_settings(
    agent: FakeDesignAgent, images_api: FakeImagesAPI
) -> None:
    await made()
    lib.update_config(design_image_models=["gpt-image-2.6-flare"])
    agent.behavior = edits()

    run = await designed(agent, size=(1536, 1024), quality="high", complexity="low", background="transparent")

    prompt = agent.runs[0].request.prompt
    assert "generate-openai-image --model gpt-image-2.6-flare" in prompt
    assert "--size 1536x1024" in prompt
    assert "--quality high" in prompt
    assert "--complexity low" in prompt
    assert "--background transparent" in prompt
    # The agent's call names no model, so it resolves to the model the agent was given.
    assert images_api.requests[-1].fields["model"] == "gpt-image-2.6-flare"
    data = started(lib.read_image_activity("cactus.png").events)[run.run_id]
    assert (data["image_model"], data["size"], data["quality"]) == ("gpt-image-2.6-flare", [1536, 1024], "high")


@pytest.mark.parametrize(
    ("given", "called"),
    [
        ("openai/gpt-image-2.6-flare", {"model": "gpt-image-2.6-sunburst"}),
        ("elevenlabs/gpt-image-2.6-sunburst", {"model": "gpt-image-2.6-sunburst"}),
        ("chatgpt", {}),
    ],
)
async def test_a_call_to_another_image_model_than_the_agent_was_given_is_refused(
    agent: FakeDesignAgent, images_api: FakeImagesAPI, given: str, called: dict[str, str]
) -> None:
    await made()
    sent = len(images_api.requests)
    agent.behavior = edits(**called)

    choice = ImageModelChoice.model_validate(given)
    run = await lib.design_image(
        prompt="Less detail.", name="cactus.png", image_provider=choice.provider, image_model=choice.model
    )
    result = await run.result()

    assert result.error is not None
    assert f"This agent was given {given} to make its images with" in result.error
    assert len(images_api.requests) == sent


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"name": "logo.svg"}, "draw_svg_image"),
        ({"name": "new.png", "marks": [BUD]}, r"no image named new\.png to edit"),
        ({"image_provider": "chatgpt", "quality": "high"}, "chatgpt does not take quality"),
        ({"image_provider": "chatgpt", "size": (1024, 1024)}, "chatgpt takes no exact size"),
        ({"size": (1000, 1000)}, "The size 1000x1000 does not work"),
        ({"image_model": "gpt-image-1"}, "not an image model the agent can be given"),
        ({"name": "cactus.jpg", "image_provider": "chatgpt"}, r"makes only \.png images"),
    ],
)
async def test_invalid_design_requests_are_refused_before_the_agent_starts(
    agent: FakeDesignAgent, kwargs: dict[str, Any], match: str
) -> None:
    passed: dict[str, Any] = {"name": "cactus.png", **kwargs}
    with pytest.raises(ImageDesignError, match=match):
        await lib.design_image(prompt="A cactus.", **passed)
    assert agent.runs == []


async def test_sessions_receive_model_guidelines_history_drafts_and_only_changes_since_last_turn(
    agent: FakeDesignAgent,
) -> None:
    # 4 calls + 1 kept draft -> new session gets the last 3 calls, draft provenance, and openai/edit guidelines.
    for said in ("Call one.", "Call two.", "Call three."):
        await made(prompt=said)
    draft_run = await lib.generate_openai_image(
        prompt="Make the pot blue.", name="cactus.png", origin="app", draft=True
    )
    draft = await draft_run.result()
    lib.add_image_version("cactus.png", drafts=[draft.run_id])

    agent.behavior = edits(prompt="Remove the bud.")
    first = await designed(agent)
    first_prompt = agent.runs[0].request.prompt
    assert '<guidelines skill="prompting-openai-images"' in first_prompt
    assert '<guidelines skill="editing-images"' in first_prompt
    assert '<skill_content name="image-design generate-openai-image">' in first_prompt
    assert "Call one." not in first_prompt
    assert "Call two." in first_prompt
    assert "Call three." in first_prompt
    assert "--draft" in first_prompt
    assert str(draft.draft) in first_prompt

    # Another manual call happens; resumed session sees only what happened since its last turn.
    await made(prompt="Make the pot green.", quality="high")
    agent.behavior = says("Done.")
    second = await designed(agent, prompt="And now?", resume_session=True)
    same_prompt = agent.runs[1].request.prompt
    assert agent.runs[1].request.resume == agent.runs[0].session_id
    assert "Make the pot green." in same_prompt
    assert "Remove the bud." not in same_prompt
    assert "<tool_information>" not in same_prompt
    assert len(started(lib.read_image_activity("cactus.png").events)[second.run_id]["since"]) == 1
    assert started(lib.read_image_activity("cactus.png").events)[first.run_id]["since"] == []

    # Switching provider on resume includes the new provider's guidelines and tool skill.
    await designed(agent, prompt="Try ChatGPT.", resume_session=True, image_provider="chatgpt")
    switched_prompt = agent.runs[2].request.prompt
    assert '<skill_content name="image-design generate-chatgpt-image">' in switched_prompt
    assert '<guidelines skill="prompting-chatgpt-images"' in switched_prompt


def test_the_guides_the_prompting_skills_point_to_are_there() -> None:
    for skill in ("prompting-openai-images", "prompting-chatgpt-images"):
        text = (tooling.SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
        named = re.findall(r"`((?:\.\./[\w-]+/)?references/[\w.-]+\.md)`", text)
        assert named
        for page in named:
            assert (tooling.SKILLS / skill / page).is_file(), page


async def test_multi_image_calls_appear_in_agent_activity_and_paginate_by_cursor(agent: FakeDesignAgent) -> None:
    await made()
    before = lib.read_image_activity("cactus.png")
    agent.behavior = makes("cactus-variant.png")

    run = await designed(agent, prompt="A variant of its own.")

    variant = lib.view_image("cactus-variant.png")
    assert variant.last_run is not None
    assert variant.last_run.parent == run.run_id
    assert variant.last_run.parent_image == lib.view_image("cactus.png").id
    activity = lib.read_image_activity("cactus.png", after=before.cursor)
    data = started(activity.events)
    assert {run.run_id, variant.last_run.id} <= set(data)
    assert data[variant.last_run.id]["name"] == "cactus-variant.png"
    assert [event.time for event in activity.events] == sorted(event.time for event in activity.events)
    assert activity.cursor is not None
    assert lib.read_image_activity("cactus.png", after=activity.cursor).events == []


async def test_concurrency_lock_cancel_and_live_steering(agent: FakeDesignAgent) -> None:
    await made()
    with pytest.raises(ImageDesignError, match=r"No agent is working on cactus\.png"):
        lib.steer_image("cactus.png", "Hello.")

    # Only one agent works on an image at a time; cancel_image stops it.
    agent.behavior = hangs
    run = await lib.design_image(prompt="Go.", name="cactus.png")
    with pytest.raises(ImageDesignError, match=r"An agent is already working on cactus\.png") as raised:
        await lib.design_image(prompt="Again.", name="cactus.png")
    assert raised.value.reason == "already-running"
    lib.cancel_image("cactus.png")
    assert (await run.result()).status == "cancelled"
    assert agent.runs[0].cancels >= 1

    # Live steering delivers message + marks to the running agent.
    agent.behavior = waits_for_a_message()
    run = await lib.design_image(prompt="Go.", name="cactus.png")
    lib.steer_image("cactus.png", "Keep the open flower.", marks=[BUD])
    assert (await run.result()).status == "done"
    message, shown = agent.runs[-1].steered[0]
    assert message.startswith("Keep the open flower.")
    assert "--marks" in message
    assert len(shown) == 1
    steered = [event for event in lib.read_image_activity("cactus.png").events if event.kind == "steered"]
    assert steered[0].data["message"] == "Keep the open flower."


async def test_marks_mask_and_references_go_with_the_request_as_files(agent: FakeDesignAgent, tmp_path: Path) -> None:
    await made()
    reference = tmp_path / "style.png"
    Image.new("RGB", (64, 48), "#2a9d8f").save(reference)
    mask = tmp_path / "mask.png"
    Image.new("RGBA", (1024, 1024), (0, 0, 0, 0)).save(mask)
    bud = Mark(shape="circle", points=[(0.4, 0.1), (0.6, 0.3)], note="Can it open?\nMake it pink.", numbered=True)

    run = await designed(agent, marks=[bud, BUD], mask=mask, references=[reference])

    request = agent.runs[0].request
    folder = Path(started(lib.read_image_activity("cactus.png").events)[run.run_id]["run_folder"])
    marks = json.loads((folder / "inputs" / "marks.json").read_text(encoding="utf-8"))
    assert marks == [bud.model_dump(mode="json", exclude={"note"}), BUD.model_dump(mode="json", exclude={"note"})]
    assert "Can it open? Make it pink." in request.prompt
    assert "this bud" in request.prompt
    assert str(folder / "inputs" / "marks.json") in request.prompt
    assert str(folder / "inputs" / "mask.png") in request.prompt
    assert str(folder / "inputs" / "reference-1.png") in request.prompt
    assert [path.name for path in request.images] == ["image.png", "marked.png", "1.png"]


async def test_add_image_version_converts_validates_and_tracks_parent_run(
    agent: FakeDesignAgent, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    await made()
    cropped = tmp_path / "cropped.png"
    Image.new("RGB", (300, 200), "#e9c46a").save(cropped)
    summary = lib.add_image_version("cactus.png", cropped)
    assert (summary.current, summary.width, summary.height, summary.versions[-1].method) == ("v2", 300, 200, "imported")

    jpeg = tmp_path / "cropped.jpg"
    Image.new("RGB", (30, 20), "#e9c46a").save(jpeg)
    assert lib.add_image_version("cactus.png", jpeg).current == "v3"

    gif = tmp_path / "moving.gif"
    frames = [Image.new("RGB", (16, 16), color) for color in ("red", "blue")]
    frames[0].save(gif, save_all=True, append_images=frames[1:])
    with pytest.raises(ImageDesignError, match="cannot be one of its versions"):
        lib.add_image_version("cactus.png", gif)

    # Parent attribution via env var + refusal of unknown parent run ID.
    run = await designed(agent)
    monkeypatch.setenv(PARENT, run.run_id)
    assert lib.add_image_version("cactus.png", cropped).versions[-1].run_id == run.run_id

    monkeypatch.setenv(PARENT, "20260101-000000-abcdef")
    with pytest.raises(ImageDesignError, match="no agent's run '20260101-000000-abcdef'") as raised:
        await lib.generate_openai_image(prompt="A cactus.", name="cactus.png")
    assert raised.value.reason == "no-such-run"


def test_the_cli_runs_the_agent_and_prints_what_it_said_last(agent: FakeDesignAgent) -> None:
    asyncio.run(made())
    agent.behavior = says("Nothing needed changing.")

    result = runner.invoke(app, ["design-image", "Check it.", "--name", "cactus.png"])

    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines()[-2:] == ["Nothing needed changing.", str(Path(".image-design") / "cactus.png")]


async def settled(name: str, done: Callable[[lib.ImageView], bool]) -> lib.ImageView:
    for _ in range(500):
        image = lib.view_image(name)
        if done(image):
            return image
        await asyncio.sleep(0.01)
    raise AssertionError(f"{name} did not settle: {lib.view_image(name)}")


def agent_ended(run_id: str | None = None) -> Callable[[lib.ImageView], bool]:
    def done(image: lib.ImageView) -> bool:
        return image.design is not None and image.design.status != "running" and image.design.run_id != run_id

    return done


async def test_the_app_starts_the_agent_and_goes_on_in_its_session(
    agent: FakeDesignAgent, images_api: FakeImagesAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    await made()
    app_server = lib.app_server(Path.cwd())

    async def design_here(detach: bool, **arguments: Any) -> lib.DesignRun:
        return await lib.design_image(**arguments)

    monkeypatch.setattr(app_server, "_generate", {**app_server._generate, "design_image": design_here})
    agent.behavior = makes("cactus.png", "cactus-b.png")

    try:
        async with Client(f"{app_server.open().url}/mcp") as client:
            begun = await client.call_tool(
                "design_image", {"prompt": "Two ideas.", "name": "cactus.png", "resume_session": False}
            )
            turn = await settled("cactus.png", agent_ended())
            listing = (await client.call_tool("list_images", {})).structured_content or {}
            agent.behavior = says("v2 is in.")
            assert turn.design is not None
            again = await client.call_tool(
                "design_image",
                {
                    "prompt": "Keep the first.",
                    "name": "cactus.png",
                    "resume_session": True,
                    "agent_provider": "claude",
                    "model": "claude-sonnet-5-6",
                    "reasoning_effort": "medium",
                },
            )
            after = await settled("cactus.png", agent_ended(turn.design.run_id))
    finally:
        app_server.close()

    assert not begun.is_error, begun.content
    assert turn.design is not None
    assert (begun.structured_content or {})["run_id"] == turn.design.run_id
    designs = {image["name"]: image["design"] for image in listing["images"]}
    assert designs["cactus.png"]["status"] == "done"
    assert designs["cactus-b.png"] is None
    assert [version.id for version in turn.versions] == ["v1", "v2"]
    assert images_api.requests[-1].fields["prompt"] == "A variant for cactus-b.png."
    assert not again.is_error, again.content
    assert after.design is not None
    assert after.design.status == "done"
    assert agent.runs[-1].request.resume == agent.runs[0].session_id
    assert agent.runs[-1].request.reasoning_effort == "medium"
    assert lib.view_image("cactus-b.png").last_run is not None
