"""The person's defaults for the tool, and the order the image's agent picks an image model in by them."""

from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from image_design import lib
from image_design.capabilities.design_image import method as design_method
from image_design.cli import app
from image_design.schemas import ImageDesignConfig, ImageDesignError, ImageModelChoice, ImageProvider

runner = CliRunner()
UNSET = {"ready": False, "problem": "Set it up."}
CHATGPT = ImageModelChoice(provider="chatgpt")


def at(provider: str, model: str | None = None) -> ImageModelChoice:
    return ImageModelChoice.model_validate({"provider": provider, "model": model})


def test_the_config_starts_at_the_tool_s_defaults_and_keeps_what_is_changed(config_directory: Path) -> None:
    before = lib.read_config()

    changed = lib.update_config(design_image_models=["chatgpt", at("elevenlabs", "muse-image-2"), "chatgpt"])
    untouched = lib.update_config()

    assert before == ImageDesignConfig()
    assert lib.config_path() == config_directory / "image-design" / "config.json"
    assert changed.design_image_models == [CHATGPT, at("elevenlabs", "muse-image-2")]
    assert untouched == changed == lib.read_config()
    assert lib.update_config(design_image_models=[]) == ImageDesignConfig()


def test_an_image_model_the_agent_cannot_be_given_is_refused_and_nothing_is_changed() -> None:
    lib.update_config(design_image_models=["chatgpt"])

    with pytest.raises(ImageDesignError, match=r"'openai/muse-image-2' is not an image model design-image can be"):
        lib.update_config(design_image_models=["openai/muse-image-2", "chatgpt"])

    assert lib.read_config().design_image_models == [CHATGPT]


def test_a_config_that_is_not_valid_says_where_it_is_and_how_to_go_back_to_the_defaults() -> None:
    lib.config_path().parent.mkdir(parents=True)
    lib.config_path().write_text('{"design_image_models": "chatgpt"}', encoding="utf-8")

    with pytest.raises(ImageDesignError, match="delete the file to go back to the tool's defaults") as raised:
        lib.list_image_methods()

    assert str(lib.config_path()) in str(raised.value)
    assert raised.value.reason == "bad-config"


def test_the_agent_is_given_the_first_image_model_of_the_order_that_is_set_up_and_makes_the_image(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    lib.update_config(design_image_models=["chatgpt", "elevenlabs/muse-image-2", "openai/gpt-image-2.6-flare"])
    methods = lib.list_image_methods()
    setups: design_method.ImageProviderSetups = {
        "openai": methods.openai,
        "chatgpt": methods.chatgpt,
        "elevenlabs": methods.elevenlabs,
    }
    without_openai = {**setups, "openai": methods.openai.model_copy(update=UNSET)}
    preferred = lib.read_config().design_image_models

    def picked(
        provider: ImageProvider | None = None, model: str | None = None, name: str = "a.png", given: Any = setups
    ) -> str:
        return str(design_method.image_model(provider, model, name, given, preferred))

    assert [str(choice) for choice in methods.design.image_models] == [
        "chatgpt",
        "elevenlabs/muse-image-2",
        "openai/gpt-image-2.6-flare",
        "openai/gpt-image-2.6-sunburst",
        "elevenlabs/gpt-image-2.6-sunburst",
        "elevenlabs/gpt-image-2.6-flare",
        "elevenlabs/gemini-nano-banana-3",
    ]
    assert methods.design.default_image_model == CHATGPT
    assert picked() == "chatgpt"
    # Neither ChatGPT nor Muse Image makes an animation, so the next in the order does.
    assert picked(name="a.gif") == "openai/gpt-image-2.6-flare"
    assert picked(provider="elevenlabs") == "elevenlabs/muse-image-2"
    # A model is the same at every provider, and goes to the first that is set up.
    assert picked(model="gpt-image-2.6-sunburst") == "openai/gpt-image-2.6-sunburst"
    assert picked(model="gpt-image-2.6-sunburst", given=without_openai) == "elevenlabs/gpt-image-2.6-sunburst"
    with pytest.raises(ImageDesignError, match=r"'muse-image-2' is not an image model openai has\. Pass one of"):
        picked(provider="openai", model="muse-image-2")
    with pytest.raises(ImageDesignError, match="ChatGPT chooses its own image model"):
        picked(provider="chatgpt", model="gpt-image-2.6-sunburst")
    with pytest.raises(ImageDesignError, match=r"which is not set up\. Set it up\."):
        picked(provider="openai", given=without_openai)


def test_a_config_kept_before_providers_were_picked_still_counts_and_a_model_no_longer_offered_is_passed_over(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    lib.config_path().parent.mkdir(parents=True)
    lib.config_path().write_text('{"design_image_models": ["gpt-image-1", "gpt-image-2.6-flare"]}', encoding="utf-8")

    design = lib.list_image_methods().design

    assert [str(choice) for choice in design.image_models[:3]] == [
        "openai/gpt-image-2.6-flare",
        "openai/gpt-image-2.6-sunburst",
        "chatgpt",
    ]
    assert design.default_image_model == at("openai", "gpt-image-2.6-flare")


def test_the_cli_shows_and_changes_the_config() -> None:
    shown = runner.invoke(app, ["config"])
    changed = runner.invoke(app, ["config", "--design-image-models", "chatgpt, elevenlabs/muse-image-2"])
    as_json = runner.invoke(app, ["config", "--json"])
    reset = runner.invoke(app, ["config", "--design-image-models", ""])
    refused = runner.invoke(app, ["config", "--design-image-models", "dall-e-3"])

    assert shown.exit_code == 0
    assert shown.output == (f"Kept in {lib.config_path()}\n- design_image_models: none, so the tool's own order\n")
    assert changed.output.endswith("- design_image_models: chatgpt, elevenlabs/muse-image-2\n")
    assert ImageDesignConfig.model_validate_json(as_json.output).design_image_models == [
        CHATGPT,
        at("elevenlabs", "muse-image-2"),
    ]
    assert reset.output.endswith("- design_image_models: none, so the tool's own order\n")
    assert refused.exit_code == 1
    assert lib.read_config() == ImageDesignConfig()
