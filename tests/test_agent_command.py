"""The `image-design` command the image's agent runs on Windows, whose shells each pass a prompt on in their own way."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from image_design.capabilities.design_image import tooling
from image_design.intelligence.interface import agent_environment
from image_design.intelligence.schemas import AgentRequest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="The command is one POSIX script elsewhere.")

POLICY = "PSExecutionPolicyPreference"
# Stands in for the CLI, in a package found before the real one.
ECHO = "import json, sys\n\n\ndef app():\n    print(json.dumps(sys.argv[1:]))\n\n\nmain = app\nif __name__ == '__main__':\n    app()\n"
PROMPTS = [
    'A poster with the headline "Second Mug" on top.',
    'A sign reading "OPEN"',
    '"OPEN" on a sign',
    'say"hi"',
    "First line.\nSecond line.\r\n\r\nLast line.\n",
    "one\ntwo",
    "Now 50% off, %PATHEXT% stays.",
    'The sign reads "Kiln & Tide" | > < ^ ! in serif.',
    "A folder C:\\some dir\\",
    'A backslash and a quote \\" and \\\\" here',
    "Costs $5, a `tick`, and 'single' quotes",
    "Caf\u00e9 \u65e5\u672c \U0001f3a8 \u201ccurly\u201d",
    "",
    'word "q" ' * 1200,
]
# Runs the command once for each prompt, with an option before and after it, and once with a single argument.
SCRIPT = """
Set-StrictMode -Version Latest
[Console]::OutputEncoding = [Text.Encoding]::UTF8
foreach ($prompt in (Get-Content -Raw -Encoding UTF8 $env:PROMPTS | ConvertFrom-Json)) {
    image-design --name x.png $prompt --draft
}
image-design list-images
image-design --path=C:\\x\\y.png --aspect-ratio=16:9 --frames 05
"""


@pytest.fixture(autouse=True)
def state(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "state"))


def names() -> set[str]:
    return {path.name for path in tooling.command_directory().iterdir()}


def test_the_command_is_a_script_for_powershell_and_the_environment_s_launcher() -> None:
    assert names() == {"image-design", "image-design.exe", "image-design.ps1"}


def test_the_script_is_left_out_where_policy_blocks_scripts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tooling, "_scripts_blocked", lambda: True)

    assert names() == {"image-design", "image-design.exe"}


def test_a_cmd_serves_an_environment_without_a_launcher(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "executable", str(tmp_path / "O'Neil" / "python.exe"))

    assert names() == {"image-design", "image-design.cmd", "image-design.ps1"}
    script = (tooling.command_directory() / "image-design.ps1").read_text(encoding="utf-8-sig")
    assert "O''Neil" in script


@pytest.mark.parametrize(
    ("policy", "blocked"),
    [
        ({}, False),
        ({"EnableScripts": 1, "ExecutionPolicy": "RemoteSigned"}, False),
        ({"EnableScripts": 1, "ExecutionPolicy": "AllSigned"}, True),
        ({"EnableScripts": 0}, True),
    ],
)
def test_a_policy_blocks_scripts_that_are_not_signed(
    monkeypatch: pytest.MonkeyPatch, policy: dict[str, str | int], blocked: bool
) -> None:
    monkeypatch.setattr(tooling, "_policy", lambda key, name: policy.get(name))

    assert tooling._scripts_blocked() is blocked


def passed_on(shell: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[list[str]]:
    """The arguments each command of SCRIPT got, run in the agent's environment on a computer that runs no scripts."""
    program = shutil.which(shell)
    if program is None:
        pytest.skip(f"{shell} is not installed.")
    package = tmp_path / "standin" / "image_design"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (package / "cli.py").write_text(ECHO, encoding="utf-8")
    prompts = tmp_path / "prompts.json"
    prompts.write_text(json.dumps(PROMPTS), encoding="utf-8")
    monkeypatch.setenv(POLICY, "Restricted")
    request = AgentRequest(
        prompt="A cactus.",
        model="any",
        timeout_seconds=None,
        path_directories=[tooling.command_directory()],
        environment=tooling.command_environment(),
    )
    environment = {
        **os.environ,
        **agent_environment(request),
        "PYTHONPATH": str(package.parent),
        "PROMPTS": str(prompts),
    }
    ran = subprocess.run(
        [program, "-NoProfile", "-Command", SCRIPT], env=environment, capture_output=True, encoding="utf-8", check=False
    )
    assert ran.stderr == ""
    return [json.loads(line) for line in ran.stdout.splitlines()]


EXPECTED = [
    *(["--name", "x.png", prompt, "--draft"] for prompt in PROMPTS),
    ["list-images"],
    ["--path=C:\\x\\y.png", "--aspect-ratio=16:9", "--frames", "05"],
]


@pytest.mark.powershell
@pytest.mark.parametrize("shell", ["powershell", "pwsh"])
def test_powershell_passes_a_prompt_on_as_it_was_written(
    shell: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    assert passed_on(shell, monkeypatch, tmp_path) == EXPECTED


@pytest.mark.powershell
def test_powershell_7_does_without_the_script(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(tooling, "_scripts_blocked", lambda: True)

    assert passed_on("pwsh", monkeypatch, tmp_path) == EXPECTED
