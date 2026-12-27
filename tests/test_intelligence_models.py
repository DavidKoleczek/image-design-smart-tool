"""Intelligence model catalog, installed-provider filtering, reasoning-effort validation, and CLI output."""

from importlib.machinery import ModuleSpec
import json

import pytest
from typer.testing import CliRunner

from image_design import lib
from image_design.cli import app
from image_design.intelligence import interface
from image_design.schemas import (
    AGENT_PROVIDERS,
    DEFAULT_INTELLIGENCE_MODELS,
    DEFAULT_REASONING_EFFORT,
    INTELLIGENCE_MODELS,
    PROVIDER_REASONING_EFFORTS,
    AgentProvider,
    ImageDesignError,
)

runner = CliRunner()


def only_installed(monkeypatch: pytest.MonkeyPatch, *agent_providers: AgentProvider) -> None:
    modules = {interface.SDK_MODULES[agent_provider] for agent_provider in agent_providers}

    def find_spec(name: str) -> ModuleSpec | None:
        return ModuleSpec(name, None) if name in modules else None

    monkeypatch.setattr(interface, "find_spec", find_spec)


def test_every_default_model_is_cataloged_and_filtered_by_installed_providers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    listed = {(model.agent_provider, model.id) for model in INTELLIGENCE_MODELS}
    for agent_provider, model in DEFAULT_INTELLIGENCE_MODELS.items():
        assert (agent_provider, model) in listed

    for agent_provider in AGENT_PROVIDERS:
        only_installed(monkeypatch, agent_provider)
        models = lib.list_intelligence_models(structured=True)
        assert models.models
        assert {model.agent_provider for model in models.models} == {agent_provider}
        assert models.default.agent_provider == agent_provider
        assert models.default.model == DEFAULT_INTELLIGENCE_MODELS[agent_provider]
        assert models.default.reasoning_effort == DEFAULT_REASONING_EFFORT

    only_installed(monkeypatch)
    empty = lib.list_intelligence_models(structured=True)
    assert empty.models == []
    assert empty.default.agent_provider == AGENT_PROVIDERS[0]


def test_cli_lists_models_as_text_json_and_when_no_provider_is_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    text = runner.invoke(app, ["list-intelligence-models"])
    as_json = runner.invoke(app, ["list-intelligence-models", "--json"])
    listing = lib.list_intelligence_models(structured=True)

    assert (text.exit_code, as_json.exit_code) == (0, 0)
    assert text.output.strip() == lib.list_intelligence_models()
    assert f"--agent-provider {listing.default.agent_provider}" in text.output.splitlines()[0]
    assert json.loads(as_json.output) == listing.model_dump(mode="json")

    only_installed(monkeypatch)
    none_installed = runner.invoke(app, ["list-intelligence-models"])
    assert none_installed.exit_code == 0
    assert "No agent provider is installed" in none_installed.output


def test_reasoning_efforts_validate_listed_models_and_fall_back_for_unlisted_models() -> None:
    claude_default = DEFAULT_INTELLIGENCE_MODELS["claude"]
    assert interface.reasoning_efforts("claude", "claude-some-future-model") == PROVIDER_REASONING_EFFORTS["claude"]
    assert interface.require_reasoning_effort("max", "claude", claude_default) == "max"
    assert interface.require_reasoning_effort("persistent", "codex", "future-codex-model") == "persistent"

    with pytest.raises(ImageDesignError, match=f"'ultra' is not a reasoning effort {claude_default} takes"):
        interface.require_reasoning_effort("ultra", "claude", claude_default)
    with pytest.raises(ImageDesignError, match=r"'extreme' is not a reasoning effort\. Pass one of: low"):
        interface.require_reasoning_effort("extreme")
