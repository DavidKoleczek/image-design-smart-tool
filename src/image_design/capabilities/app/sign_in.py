"""Signing in to an image provider from the app, in a terminal window of its own."""

import subprocess
import sys

from image_design.intelligence.interface import mcp_sign_in, resolve_agent_provider
from image_design.schemas import ImageDesignError
from image_design.shared.elevenlabs import ELEVENLABS

SIGN_IN = [sys.executable, "-m", "image_design.cli", "sign-in-image-provider", "--agent-provider"]


def sign_in_in_window() -> None:
    """Sign the first installed agent provider in to ElevenLabs in a window the person can follow it in, and return
    once it is."""
    agent_provider = resolve_agent_provider()
    if sys.platform == "win32":
        console = subprocess.CREATE_NEW_CONSOLE
        if subprocess.run([*SIGN_IN, agent_provider], check=False, creationflags=console).returncode == 0:
            return
    raise ImageDesignError(
        f"The sign-in to ElevenLabs did not finish. Run `{mcp_sign_in(agent_provider, ELEVENLABS)}` in a terminal.",
        "mcp-not-signed-in",
    )
