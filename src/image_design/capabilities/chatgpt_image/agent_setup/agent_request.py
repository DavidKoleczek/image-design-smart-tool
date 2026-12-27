"""Everything the Codex agent making a ChatGPT image is given: its prompt template and generated-image folder, in the
request Codex starts from."""

import json
from pathlib import Path
from string import Template

from image_design.intelligence.schemas import AgentRequest
from image_design.schemas import ReasoningEffort

# What the agent is asked. It passes the image prompt to the image tool as written.
REQUEST = Template((Path(__file__).parent / "prompts" / "request.md").read_text(encoding="utf-8"))
# The run's own timeout stops the agent. The agent's is a backstop, so it never ends the run first.
AGENT_GRACE_SECONDS = 60


def agent_request(
    prompt: str,
    images: list[Path],
    transparent: bool,
    model: str,
    reasoning_effort: ReasoningEffort,
    timeout_seconds: int,
    generated_images: Path,
) -> AgentRequest:
    """What the Codex agent is started with to make one image through its image generation tool."""
    return AgentRequest(
        prompt=REQUEST.substitute(
            prompt=prompt,
            paths=json.dumps([str(path) for path in images]),
            transparent=json.dumps(transparent),
        ),
        model=model,
        reasoning_effort=reasoning_effort,
        timeout_seconds=timeout_seconds + AGENT_GRACE_SECONDS,
        generated_images=generated_images,
    )
