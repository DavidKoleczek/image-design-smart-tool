"""Creating and editing images through ElevenLabs, with its MCP server faked, from the library and the CLI."""

import asyncio
from datetime import UTC, datetime
from io import BytesIO
import json
from pathlib import Path
from typing import Any

from fake_design import FakeDesignAgent, edits, fake_designer
from fake_elevenlabs import SIZE, FakeElevenLabs
from fake_openai import picture
from PIL import Image
import pytest
from typer.testing import CliRunner

from image_design import lib
from image_design.capabilities.elevenlabs_image import service
from image_design.capabilities.image_providers import image_providers
from image_design.cli import app
from image_design.schemas import ImageDesignError, ImageResult, Mark
from image_design.shared import elevenlabs as shared_elevenlabs
from image_design.shared.images import runs
from image_design.shared.images.marks import COPY_NOTE

runner = CliRunner()
POT = Mark(shape="circle", points=[(0.2, 0.2), (0.8, 0.8)], note="this pot")
IMAGES = Path(".image-design")


@pytest.fixture
def elevenlabs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> FakeElevenLabs:
    """ElevenLabs faked, in a workspace of its own named `garden`."""
    fake = FakeElevenLabs()
    monkeypatch.setattr(shared_elevenlabs, "mcp_connection", fake.connection)
    monkeypatch.setattr(service, "_put", fake.put)
    monkeypatch.setattr(service, "_downloaded", fake.get)
    monkeypatch.setattr(runs, "POLL_SECONDS", 0.01)
    (tmp_path / "garden").mkdir()
    monkeypatch.chdir(tmp_path / "garden")
    return fake


@pytest.fixture
def design_agent(
    elevenlabs: FakeElevenLabs, monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> FakeDesignAgent:
    return fake_designer(monkeypatch, tmp_path_factory.mktemp("state"))


async def made(prompt: str = "A cactus.", name: str = "cactus.png", **arguments: Any) -> ImageResult:
    run = await lib.generate_elevenlabs_image(prompt=prompt, name=name, **arguments)
    return await run.result()


def size_of(content: bytes) -> tuple[int, int]:
    with Image.open(BytesIO(content)) as image:
        return image.size


async def test_an_image_is_created_then_edited_on_one_node_of_the_workspace_s_flow(elevenlabs: FakeElevenLabs) -> None:
    Path("style.png").write_bytes(picture(40, 30, "green"))
    Path("pattern.png").write_bytes(picture(50, 50, "blue"))

    run = await lib.generate_elevenlabs_image(prompt="A cactus.", name="cactus.png", references=[Path("style.png")])
    created, events = await run.result(), [event async for event in run.events()]
    marked = await made("Make the pot blue.", marks=[POT], references=[Path("style.png"), Path("pattern.png")])
    plain = await made("Again.", model="muse-image-2")

    assert (created.status, created.error) == ("done", None)
    with Image.open(created.path) as image:
        assert image.format == "PNG"
    assert created.usage is not None
    assert (created.usage.credits, created.usage.cost) == (30.3, 0.0061)
    assert events[1].kind == "sent"
    assert events[1].data["node_url"] == "https://elevenlabs.io/app/flows/FLOW1?node=NODE2"
    assert [version.id for result in (created, marked, plain) for version in result.versions] == ["v1", "v2", "v3"]
    # One flow, named after the workspace, with one node for the image and what its last call sent.
    assert elevenlabs.names == ["garden (Image Design)"]
    image_nodes = [node for node in elevenlabs.flows["FLOW1"].values() if "model" in node]
    assert [(node["label"], node["model"], len(node["images"])) for node in image_nodes] == [
        ("cactus.png", "muse-image-2", 1)
    ]
    assert len(elevenlabs.flows["FLOW1"]) == 2
    first, second, third = elevenlabs.runs
    assert (first["model"], first["prompt"], len(first["images"])) == ("gpt-image-2.6-sunburst", "A cactus.", 1)
    # The image, its marked copy, then the references, in the order the prompt numbers them.
    assert [size_of(content) for content in second["images"]] == [SIZE, SIZE, (40, 30), (50, 50)]
    assert second["images"][0] != second["images"][1]
    assert second["prompt"].startswith(f"Make the pot blue.\n\n{COPY_NOTE}\n- Mark 1 is a red circle: this pot.")
    assert [size_of(content) for content in third["images"]] == [SIZE]


async def test_an_edit_keeps_the_image_s_shape_unless_it_is_told_otherwise(elevenlabs: FakeElevenLabs) -> None:
    IMAGES.mkdir()
    (IMAGES / "wide.png").write_bytes(picture(2304, 1536, "green"))

    await made(name="new.png")
    await made(name="wide.png", model="gemini-nano-banana-3")
    (IMAGES / "wide.png").write_bytes(picture(2304, 1536, "blue"))
    await made(name="wide.png")
    await made(name="wide.png", aspect_ratio="1:1", quality="low", background="transparent")

    new, tiered, exact, told = (sent["parameters"] for sent in elevenlabs.runs)
    size_unset = {"custom_width": None, "custom_height": None, "output_format": "png"}
    assert new == {"aspect_ratio": "auto", **size_unset}
    assert tiered == {"aspect_ratio": "auto", "resolution": "2K"}
    assert exact == {"custom_width": 2304, "custom_height": 1536, "output_format": "png"}
    assert (told["aspect_ratio"], told["quality"], told["background"]) == ("1:1", "low", "transparent")
    assert told["custom_width"] is None


async def test_an_animation_is_made_and_an_edit_keeps_its_length(elevenlabs: FakeElevenLabs) -> None:
    created = await made(name="cactus.gif", frames=6, frame_ms=100, aspect_ratio="1:1")
    edited = await made(name="cactus.gif", frame=2)

    assert created.versions[0].frames == edited.versions[0].frames == 6
    sent = elevenlabs.runs[1]["parameters"]
    assert (sent["output_format"], sent["frame_count"], sent["frame_duration_ms"]) == ("gif", 6, 100)


async def test_calls_at_once_share_the_flow_and_each_runs_with_its_own_settings(elevenlabs: FakeElevenLabs) -> None:
    await made()

    results = await asyncio.gather(
        *(made(prompt, draft=True) for prompt in ("Blue.", "Red.")), made("A fern.", name="fern.png")
    )

    assert [result.status for result in results] == ["done"] * 3
    assert sorted(sent["prompt"] for sent in elevenlabs.runs[1:]) == ["A fern.", "Blue.", "Red."]
    assert elevenlabs.names == ["garden (Image Design)"]
    assert [version.id for version in lib.view_image("cactus.png").versions] == ["v1"]


async def test_what_was_deleted_in_elevenlabs_is_made_again_and_a_new_flow_can_be_asked_for(
    elevenlabs: FakeElevenLabs,
) -> None:
    await made()
    [(_, node)] = [(key, node) for key, node in elevenlabs.flows["FLOW1"].items() if "model" in node]
    elevenlabs.flows["FLOW1"].clear()
    without_its_node = await made()
    # The person wired another image to it, which the call does not send.
    changed = next(node for node in elevenlabs.flows["FLOW1"].values() if "model" in node)
    elevenlabs.flows["FLOW1"]["THEIRS"] = {"asset": "ASSET1"}
    changed["images"].append("THEIRS")
    rewired = await made()
    elevenlabs.flows.clear()
    without_its_flow = await made()
    on_a_new_one = await made(new_flow=True)

    results = (without_its_node, rewired, without_its_flow, on_a_new_one)
    assert [result.status for result in results] == ["done"] * 4
    assert node["label"] == "cactus.png"
    assert [len(sent["images"]) for sent in elevenlabs.runs] == [0, 1, 1, 1, 1]
    assert elevenlabs.names == [
        "garden (Image Design)",
        "garden (Image Design) 2",
        "garden (Image Design) 3",
    ]


async def test_a_failure_says_what_happened_and_where_the_image_is(elevenlabs: FakeElevenLabs) -> None:
    elevenlabs.signed_out = {"codex"}
    through_claude = await made()
    elevenlabs.status = "failed"
    failed = await made(name="fern.png")
    elevenlabs.signed_out = {"codex", "claude"}
    signed_out = await made(name="moss.png")

    # Any one agent provider's sign-in is enough.
    assert through_claude.status == "done"
    assert elevenlabs.agent_providers[:2] == ["codex", "claude"]
    assert failed.status == "failed"
    assert failed.error == (
        "ElevenLabs could not make the image: The prompt was refused. Its node: "
        "https://elevenlabs.io/app/flows/FLOW1?node=NODE2"
    )
    assert signed_out.error == "codex is not signed in."


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"model": "seedream"}, "'seedream' is not an image model the tool offers through ElevenLabs"),
        ({"name": "cactus.jpg"}, r"makes \.png and \.gif images through ElevenLabs"),
        ({"model": "muse-image-2", "name": "cactus.gif"}, r"makes \.png images through ElevenLabs"),
        ({"model": "muse-image-2", "quality": "high"}, "muse-image-2 does not take quality"),
        ({"model": "muse-image-2", "size": (1024, 1024)}, "Muse Image 2 takes no exact size"),
        ({"aspect_ratio": "7:5"}, "does not take '7:5' as its aspect_ratio"),
        ({"aspect_ratio": "1:1", "size": (1024, 1024)}, "Pass one or the other"),
        ({"size": (1000, 1000)}, "The nearest size that works is"),
        ({"name": "cactus.gif", "frames": 7}, "makes a .gif of 2, 3, 4, 5, 6, 8, 9, 12, 16 frames"),
        ({"marks": [POT]}, "There is no image named cactus.png to edit"),
        ({"references": [Path("style.png")] * 11}, "takes at most 10 images"),
    ],
)
async def test_what_the_model_cannot_take_is_refused_before_anything_is_sent(
    elevenlabs: FakeElevenLabs, arguments: dict[str, Any], message: str
) -> None:
    Path("style.png").write_bytes(picture(40, 30, "green"))
    asked: dict[str, Any] = {"prompt": "A cactus.", "name": "cactus.png", **arguments}

    with pytest.raises(ImageDesignError, match=message):
        await made(**asked)
    with pytest.raises(ImageDesignError, match=message):
        lib.preview_elevenlabs_image_request(**asked)

    assert elevenlabs.asked == []
    assert lib.list_images().images == []


async def test_a_preview_is_what_the_request_sends(elevenlabs: FakeElevenLabs) -> None:
    Path("style.png").write_bytes(picture(40, 30, "green"))
    await made()
    request: dict[str, Any] = {"marks": [POT], "references": [Path("style.png")], "model": "gemini-nano-banana-3"}

    preview = lib.preview_elevenlabs_image_request(prompt="Make it blue.", name="cactus.png", **request)
    await made("Make it blue.", **request)

    sent = elevenlabs.runs[-1]
    assert (preview.method, preview.edits, preview.prompt) == ("elevenlabs", True, sent["prompt"])
    assert [image.role for image in preview.images] == ["source", "marked-copy", "reference"]
    assert preview.parameters == {"model": sent["model"], **sent["parameters"]}


async def test_the_image_s_agent_makes_its_images_at_the_provider_it_was_given(
    elevenlabs: FakeElevenLabs, design_agent: FakeDesignAgent
) -> None:
    await made()
    design_agent.behavior = edits(provider="elevenlabs")
    given: dict[str, Any] = {"image_provider": "elevenlabs", "image_model": "gemini-nano-banana-3"}
    picked: dict[str, Any] = {"aspect_ratio": "3:2", "resolution": "2K", "thinking_level": "high"}

    run = await lib.design_image(prompt="Less detail.", name="cactus.png", **picked, **given)
    result = await run.result()
    design_agent.behavior = edits(provider="openai")
    refused = await (await lib.design_image(prompt="More.", name="cactus.png", **given)).result()

    assert result.error is None
    prompt = design_agent.runs[0].request.prompt
    assert "You should use `image-design generate-elevenlabs-image --model gemini-nano-banana-3`" in prompt
    assert '<guidelines skill="prompting-nano-banana-images"' in prompt
    assert "- aspect ratio: 3:2 (`--aspect-ratio 3:2`)" in prompt
    assert "- thinking level: high (`--thinking-level high`)" in prompt
    # The history is told as the command that would make each call again.
    assert "image-design generate-elevenlabs-image --name cactus.png --model gpt-image-2.6-sunburst" in prompt
    # The agent's call names no model, so it goes to the one the agent was given.
    assert elevenlabs.runs[-1]["model"] == "gemini-nano-banana-3"
    assert refused.error is not None
    assert "Make the call with generate-elevenlabs-image with --model gemini-nano-banana-3" in refused.error
    with pytest.raises(ImageDesignError, match="does not take quality"):
        await lib.design_image(prompt="More.", name="cactus.png", quality="high", **given)


async def test_the_listing_has_the_flow_and_the_credits_as_they_were_before_the_last_image(
    elevenlabs: FakeElevenLabs,
) -> None:
    before = lib.list_images()
    await made()
    await made("Bluer.")
    listed, text = lib.list_images(), runner.invoke(app, ["list-images"]).stdout
    elevenlabs.counts = False
    uncounted = await made("Greener.")

    assert (before.flow, before.credits) == (None, None)
    assert listed.flow is not None
    assert (listed.flow.name, listed.flow.url) == ("garden (Image Design)", "https://elevenlabs.io/app/flows/FLOW1")
    assert listed.credits is not None
    assert (listed.credits.used, listed.credits.limit) == (1230, 100_000)
    assert listed.credits.resets == datetime(2027, 1, 1, tzinfo=UTC)
    assert "ElevenLabs, before the last image: 1,230 of 100,000 credits used. They start over on 2027-01-01." in text
    # A sign-in that cannot read them still makes images, and leaves what was last read.
    assert uncounted.status == "done"
    assert lib.list_images().credits == listed.credits


def test_the_cli_makes_an_image_and_says_where_it_is(elevenlabs: FakeElevenLabs) -> None:
    options = ["--model", "gemini-nano-banana-3", "--aspect-ratio", "4:3", "--thinking-level", "high"]
    created = runner.invoke(app, ["generate-elevenlabs-image", "A cactus.", "--name", "cactus.png", *options])
    as_json = runner.invoke(app, ["generate-elevenlabs-image", "Bluer.", "--name", "cactus.png", "--json"])

    assert created.exit_code == 0
    assert created.stdout.strip() == str(IMAGES / "cactus.png")
    assert "https://elevenlabs.io/app/flows/FLOW1?node=NODE1" in created.stderr
    assert "Used 30 credits, about $0.006." in created.stderr
    assert elevenlabs.runs[0]["parameters"] == {"aspect_ratio": "4:3", "thinking_level": "high"}
    events = [json.loads(line) for line in as_json.stdout.splitlines()]
    assert [event["kind"] for event in events] == ["started", "sent", "version", "finished"]


def test_the_image_providers_say_what_is_set_up_and_signing_in_is_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    signed_in = {"codex": False, "claude": True}
    monkeypatch.setattr(image_providers, "agent_signed_in_with", lambda agent_provider: "API key")
    monkeypatch.setattr(image_providers, "mcp_signed_in", lambda agent_provider, server: signed_in[agent_provider])
    monkeypatch.setattr(image_providers, "sign_in_to_mcp", lambda agent_provider, server: None)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    listed = runner.invoke(app, ["list-image-providers"])
    refused = runner.invoke(app, ["sign-in-image-provider"])
    signed_in["codex"] = True
    accepted = runner.invoke(app, ["sign-in-image-provider"])

    command = "image-design sign-in-image-provider --image-provider elevenlabs --agent-provider codex"
    assert listed.stdout.splitlines() == [
        "- openai: ready",
        "- chatgpt: not set up. Sign in once in a terminal with `codex login`.",
        "  - codex: Codex is signed in with API key. Sign in with ChatGPT.",
        "- elevenlabs: ready",
        f"  - codex: not signed in. Run {command}",
        "  - claude: signed in",
    ]
    assert isinstance(refused.exception, ImageDesignError)
    assert refused.exception.reason == "mcp-not-signed-in"
    assert accepted.stdout == "codex is signed in to elevenlabs.\n"
