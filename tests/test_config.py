"""User tool config persistence, migration, validation, design-model selection order, and CLI round-trip."""

from pathlib import Path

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


def test_config_persists_deduplicates_refuses_invalid_and_resets(config_directory: Path) -> None:
    assert lib.read_config() == ImageDesignConfig()
    assert lib.config_path() == config_directory / "image-design" / "config.json"

    changed = lib.update_config(design_image_models=["chatgpt", at("elevenlabs", "muse-image-2"), "chatgpt"])
    assert changed.design_image_models == [CHATGPT, at("elevenlabs", "muse-image-2")]
    assert lib.update_config() == changed == lib.read_config()

    # Invalid model is refused without altering saved config.
    with pytest.raises(ImageDesignError, match=r"'openai/muse-image-2' is not an image model design-image can be"):
        lib.update_config(design_image_models=["openai/muse-image-2", "chatgpt"])
    assert lib.read_config() == changed

    assert lib.update_config(design_image_models=[]) == ImageDesignConfig()


def test_corrupt_and_legacy_config_files_are_handled_gracefully(monkeypatch: pytest.MonkeyPatch) -> None:
    lib.config_path().parent.mkdir(parents=True)
    lib.config_path().write_text('{"design_image_models": "chatgpt"}', encoding="utf-8")

    with pytest.raises(ImageDesignError, match="delete the file to go back to the tool's defaults") as raised:
        lib.list_image_methods()
    assert str(lib.config_path()) in str(raised.value)
    assert raised.value.reason == "bad-config"

    # Legacy provider-less model IDs still map to OpenAI and removed models are skipped.
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    lib.config_path().write_text('{"design_image_models": ["gpt-image-1", "gpt-image-2.6-flare"]}', encoding="utf-8")
    design = lib.list_image_methods().design
    assert design.default_image_model == at("openai", "gpt-image-2.6-flare")
    assert design.image_models[0] == at("openai", "gpt-image-2.6-flare")


def test_design_model_selection_respects_config_order_format_and_provider_readiness(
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
    without_openai: design_method.ImageProviderSetups = {
        **setups,
        "openai": methods.openai.model_copy(update=UNSET),
    }
    preferred = lib.read_config().design_image_models

    def picked(
        provider: ImageProvider | None = None,
        model: str | None = None,
        name: str = "a.png",
        given: design_method.ImageProviderSetups = setups,
    ) -> str:
        return str(design_method.image_model(provider, model, name, given, preferred))

    assert [str(c) for c in methods.design.image_models[:3]] == [
        "chatgpt",
        "elevenlabs/muse-image-2",
        "openai/gpt-image-2.6-flare",
    ]
    assert methods.design.default_image_model == CHATGPT
    assert picked() == "chatgpt"
    # Neither ChatGPT nor Muse Image makes a GIF, so the next capable model in order wins.
    assert picked(name="a.gif") == "openai/gpt-image-2.6-flare"
    assert picked(provider="elevenlabs") == "elevenlabs/muse-image-2"
    # A model ID shared across providers resolves to the first provider that is ready.
    assert picked(model="gpt-image-2.6-sunburst") == "openai/gpt-image-2.6-sunburst"
    assert picked(model="gpt-image-2.6-sunburst", given=without_openai) == "elevenlabs/gpt-image-2.6-sunburst"

    with pytest.raises(ImageDesignError, match=r"'muse-image-2' is not an image model openai has"):
        picked(provider="openai", model="muse-image-2")
    with pytest.raises(ImageDesignError, match="ChatGPT chooses its own image model"):
        picked(provider="chatgpt", model="gpt-image-2.6-sunburst")
    with pytest.raises(ImageDesignError, match=r"which is not set up\. Set it up\."):
        picked(provider="openai", given=without_openai)


def test_cli_shows_updates_resets_and_validates_config() -> None:
    shown = runner.invoke(app, ["config"])
    changed = runner.invoke(app, ["config", "--design-image-models", "chatgpt, elevenlabs/muse-image-2"])
    as_json = runner.invoke(app, ["config", "--json"])
    reset = runner.invoke(app, ["config", "--design-image-models", ""])
    refused = runner.invoke(app, ["config", "--design-image-models", "dall-e-3"])

    assert shown.exit_code == 0
    assert str(lib.config_path()) in shown.output
    assert changed.output.endswith("- design_image_models: chatgpt, elevenlabs/muse-image-2\n")
    assert ImageDesignConfig.model_validate_json(as_json.output).design_image_models == [
        CHATGPT,
        at("elevenlabs", "muse-image-2"),
    ]
    assert reset.output.endswith("- design_image_models: none, so the tool's own order\n")
    assert refused.exit_code == 1
    assert lib.read_config() == ImageDesignConfig()
