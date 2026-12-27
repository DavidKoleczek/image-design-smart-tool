from contextlib import AbstractContextManager
from pathlib import Path
from typing import Literal, overload

from image_design.capabilities.agent_providers import agent_providers
from image_design.capabilities.app import folders as app_folders
from image_design.capabilities.app import mcp_server as app_server_module
from image_design.capabilities.app import server as app_module
from image_design.capabilities.app import settings as app_settings
from image_design.capabilities.app import showing as app_showing
from image_design.capabilities.app import sign_in as app_sign_in
from image_design.capabilities.app import windows_app as app_windows_app
from image_design.capabilities.app import workspaces as app_workspaces
from image_design.capabilities.app.mcp_server import AppServer
from image_design.capabilities.chatgpt_image import generate as chatgpt_image
from image_design.capabilities.chatgpt_image import method as chatgpt_method
from image_design.capabilities.config import config as config_module
from image_design.capabilities.design_image import design
from image_design.capabilities.design_image import method as design_method
from image_design.capabilities.design_image import steering as design_steering
from image_design.capabilities.design_image.runs import DesignRun
from image_design.capabilities.elevenlabs_image import flows as elevenlabs_flows
from image_design.capabilities.elevenlabs_image import generate as elevenlabs_image
from image_design.capabilities.elevenlabs_image import method as elevenlabs_method
from image_design.capabilities.image_providers import image_providers
from image_design.capabilities.intelligence_models import intelligence_models
from image_design.capabilities.manage_images import activity as image_activity
from image_design.capabilities.manage_images import folders as image_folders
from image_design.capabilities.manage_images import imports as image_imports
from image_design.capabilities.manage_images import manage_images
from image_design.capabilities.manage_images import relink as image_relink
from image_design.capabilities.manage_images import versions as image_versions
from image_design.capabilities.openai_image import generate
from image_design.capabilities.openai_image import key as openai_key
from image_design.capabilities.openai_image import method as openai_method
from image_design.capabilities.svg_image import check as svg_check
from image_design.capabilities.svg_image import draw as svg_draw
from image_design.capabilities.svg_image import method as svg_method
from image_design.capabilities.svg_image import steering as svg_steering
from image_design.capabilities.svg_image.runs import SvgRun
from image_design.core import manifest
from image_design.core import skill as skill_module
from image_design.intelligence.interface import Intelligence
from image_design.schemas import (
    DEFAULT_CHATGPT_REASONING_EFFORT,
    DEFAULT_REASONING_EFFORT,
    NOT_GIVEN,
    AgentProvider,
    AgentProviders,
    ImageActivity,
    ImageDesignConfig,
    ImageImports,
    ImageListing,
    ImageMethods,
    ImageModelChoice,
    ImageProvider,
    ImageProviders,
    ImageRelinking,
    ImageRequestPreview,
    ImageSummary,
    ImageView,
    IntelligenceModels,
    Manifest,
    Mark,
    NotGiven,
    OpenAIImageBackground,
    OpenAIImageComplexity,
    OpenAIImageQuality,
    OpenAIKeyStatus,
    ReasoningEffort,
    SvgCheck,
)
from image_design.shared.images import runs
from image_design.shared.images.runs import ImageRun


async def generate_openai_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    mask: Path | None = None,
    version: str | None = None,
    frame: int | None = None,
    model: str | None = None,
    size: tuple[int, int] | None = None,
    quality: OpenAIImageQuality | None = None,
    complexity: OpenAIImageComplexity | None = None,
    background: OpenAIImageBackground | None = None,
    compression: int | None = None,
    frames: int | None = None,
    frame_ms: int | None = None,
    previews: int = 0,
    timeout_seconds: int = 600,
    origin: str | None = None,
    detach: bool = False,
    parent: str | None = None,
    draft: bool = False,
) -> ImageRun:
    """Create or edit an image with an OpenAI image model through the Images API. Model-backed.

    A `name` new to the workspace creates the image, and the name of one that exists edits it, overwriting its file.
    Every image made is kept as a version, which `restore_image_version` puts back. A draft instead tries an edit
    without changing the image. Needs the openai extra and an `OPENAI_API_KEY`. A request is never retried.

    Args:
        prompt: What to make, or what to change.
        name: The image's path in the workspace's images. Its extension sets the format: .png, .jpg, .webp, or .gif.
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images; the working
            directory when None.
        references: Other images to send with the prompt, such as for a style or a subject. A PNG, JPEG, or WebP is
            sent as it is, and any other image, such as an SVG, as a PNG at its own size.
        marks: Shapes drawn over the image being edited, sent as a separate layer, to show what the prompt refers to.
        mask: An image the image's size, transparent where the model may make changes; for edits of still images.
        version: The version to edit; the one in the image's file when None.
        frame: When the image being edited is an animation, the frame to send; the first when None.
        model: `gpt-image-2.6-sunburst` when None, or `gpt-image-2.6-flare`.
        size: Width and height; the API's default when None, and the edited image's size for an edit.
        quality: The API's default when None.
        complexity: How much the model plans the image; the API's default when None.
        background: `transparent` needs a .png or .webp; the API's default when None.
        compression: 0 to 100, for a .jpg or .webp.
        frames: For a .gif, 2 to 16 frames.
        frame_ms: For a .gif, how long each frame shows, 20 to 2000.
        previews: In-progress images the API sends before the final one, 0 to 3.
        timeout_seconds: How long the request may take before it is stopped.
        origin: Who asked, such as `app`.
        detach: Run the request in a process of its own, which goes on when the caller exits.
        parent: The run of the image's agent that makes the call, from `design_image`; the one the
            IMAGE_DESIGN_PARENT environment variable names when None, which that agent's processes have.
        draft: Edit `version`, or the version in the image's file, and keep the result apart, in the run's folder,
            rather than as a version, leaving the image as it is. Drafts on an image can go at the same time as each
            other and as a call that is not one. `add_image_version` keeps a draft as the next version.

    Returns:
        The run, once the request is sent. Its `events()` yields each step, including `preview` events with the path of
        an in-progress image, and `result()` waits for the `ImageResult`, whose `draft` is a draft's file.
    """
    return await generate.generate_openai_image(
        prompt=prompt,
        name=name,
        workspace=workspace,
        references=references,
        marks=marks,
        mask=mask,
        version=version,
        frame=frame,
        model=model,
        size=size,
        quality=quality,
        complexity=complexity,
        background=background,
        compression=compression,
        frames=frames,
        frame_ms=frame_ms,
        previews=previews,
        timeout_seconds=timeout_seconds,
        origin=origin,
        detach=detach,
        parent=parent,
        draft=draft,
    )


async def generate_chatgpt_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    version: str | None = None,
    transparent: bool = False,
    model: str | None = None,
    reasoning_effort: ReasoningEffort = DEFAULT_CHATGPT_REASONING_EFFORT,
    timeout_seconds: int = 600,
    origin: str | None = None,
    detach: bool = False,
    intelligence: Intelligence | None = None,
    parent: str | None = None,
    draft: bool = False,
) -> ImageRun:
    """Create or edit an image with the image generation built into Codex. Agentic.

    A Codex agent passes the request to its image tool. It uses the ChatGPT account Codex is signed in with, so it
    counts against that plan and needs no API key; with any other sign-in it raises before anything is sent. ChatGPT
    chooses the image model, the size, and the quality, and the image is always a PNG. Needs the codex extra.

    Args:
        prompt: What to make, or what to change. It is passed to the image tool as written.
        name: The image's path in the workspace's images, ending in .png. A new name creates the image, and one that
            exists edits it, overwriting its file.
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images; the working
            directory when None.
        references: Other images to send with the prompt. A request sends at most five images, counting the image
            being edited and its marked copy.
        marks: Shapes drawn on a copy of the image being edited, to show what the prompt refers to. The copy is sent
            second, so with marks the references start at image 3.
        version: The version to edit; the one in the image's file when None.
        transparent: Ask for a transparent background.
        model: The Codex model that passes the request on, not the image model; Codex's default when None.
        reasoning_effort: That model's reasoning effort.
        timeout_seconds: How long the request may take before it is stopped.
        origin: Who asked, such as `app`.
        detach: Run the request in a process of its own, which goes on when the caller exits.
        intelligence: An agent to use in place of Codex, such as a fake in tests. Not with `detach`.
        parent: The run of the image's agent that makes the call, as for `generate_openai_image`.
        draft: Try the edit without changing the image, as for `generate_openai_image`.

    Returns:
        The run, once the agent has started. Its `result()` waits for the `ImageResult`, whose `usage` is None since
        the plan, not the tokens, pays for it.
    """
    return await chatgpt_image.generate_chatgpt_image(
        prompt=prompt,
        name=name,
        workspace=workspace,
        references=references,
        marks=marks,
        version=version,
        transparent=transparent,
        model=model,
        reasoning_effort=reasoning_effort,
        timeout_seconds=timeout_seconds,
        origin=origin,
        detach=detach,
        intelligence=intelligence,
        parent=parent,
        draft=draft,
    )


async def generate_elevenlabs_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    version: str | None = None,
    frame: int | None = None,
    model: str | None = None,
    aspect_ratio: str | None = None,
    resolution: str | None = None,
    size: tuple[int, int] | None = None,
    quality: str | None = None,
    background: str | None = None,
    thinking_level: str | None = None,
    frames: int | None = None,
    frame_ms: int | None = None,
    new_flow: bool = False,
    timeout_seconds: int = 600,
    origin: str | None = None,
    detach: bool = False,
    parent: str | None = None,
    draft: bool = False,
) -> ImageRun:
    """Create or edit an image with an image model ElevenLabs serves, through its MCP server. Model-backed.

    It spends the credits of the ElevenLabs account that an installed agent provider is signed in to, which
    `sign_in_image_provider` does once. No agent runs. Each image has a node on the workspace's flow in ElevenLabs,
    where every image made for it stays.

    Args:
        prompt: What to make, or what to change.
        name: The image's path in the workspace's images. A .png, or a .gif with a model that makes one. A new name
            creates the image, and one that exists edits it, overwriting its file.
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images; the working
            directory when None.
        references: Other images to send with the prompt. Each model takes a most, counting the image being edited and
            its marked copy.
        marks: Shapes drawn on a copy of the image being edited, to show what the prompt refers to. The copy is sent
            second, so with marks the references start at image 3.
        version: The version to edit; the one in the image's file when None.
        frame: When the image being edited is an animation, the frame to send; the first when None.
        model: `gpt-image-2.6-sunburst` when None. `list_image_methods` returns the others, and the settings each one
            takes with their values.
        aspect_ratio: When None, the shape of the image being edited, and for a new image the model's choice.
        resolution: When None, the one nearest the image being edited, and for a new image ElevenLabs's default.
        size: An exact width and height in place of `aspect_ratio` and `resolution`, for a model that takes one.
        quality, background, thinking_level: ElevenLabs's default when None.
        frames, frame_ms: For a .gif, how many frames it has and how long each shows; an edit keeps the image's own.
        new_flow: Make a new flow for the workspace's images from this one on.
        timeout_seconds: How long the request may take before it is stopped. ElevenLabs goes on making an image it
            started, and charges for it.
        origin: Who asked, such as `app`.
        detach: Run the request in a process of its own, which goes on when the caller exits.
        parent: The run of the image's agent that makes the call, as for `generate_openai_image`.
        draft: Try the edit without changing the image, as for `generate_openai_image`.

    Returns:
        The run, once the request is checked. Its `events()` include `sent`, whose data has the `node_url` of the
        image in ElevenLabs, and `result()` waits for the `ImageResult`, whose `usage` has the credits.
    """
    request = elevenlabs_image.request_of(
        prompt=prompt,
        name=name,
        workspace=workspace,
        references=references,
        marks=marks,
        version=version,
        frame=frame,
        model=model,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        size=size,
        quality=quality,
        background=background,
        thinking_level=thinking_level,
        frames=frames,
        frame_ms=frame_ms,
        new_flow=new_flow,
        timeout_seconds=timeout_seconds,
        origin=origin,
        parent=parent,
        draft=draft,
    )
    return await elevenlabs_image.generate_elevenlabs_image(request, detach)


async def design_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    mask: Path | None = None,
    version: str | None = None,
    frame: int | None = None,
    resume_session: bool | str = False,
    image_provider: ImageProvider | None = None,
    image_model: str | None = None,
    size: tuple[int, int] | None = None,
    quality: OpenAIImageQuality | None = None,
    complexity: OpenAIImageComplexity | None = None,
    background: OpenAIImageBackground | None = None,
    aspect_ratio: str | None = None,
    resolution: str | None = None,
    thinking_level: str | None = None,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    reasoning_effort: ReasoningEffort = DEFAULT_REASONING_EFFORT,
    timeout_seconds: int | None = None,
    origin: str | None = None,
    detach: bool = False,
    intelligence: Intelligence | None = None,
) -> DesignRun:
    """Create or edit an image with an agent that writes the image calls and makes them. Agentic.

    The agent has a shell in the workspace and drives this tool's own commands, with skills for the craft: it looks at
    the image and its history, and writes each call to the image model it is given and makes it, with the image
    provider's own function, such as `generate_openai_image`, choosing every other argument of the call itself. It may
    make several images, write scripts for exact work, and read the project. Needs the codex or claude extra, and the
    image provider set up.

    Args:
        prompt: What the person wants, for the agent; not what an image model receives.
        name: The image's path in the workspace's images, not an SVG. A new name creates the image.
        workspace: The top-level directory of the user's project, where the agent runs and whose `.image-design` holds
            the images; the working directory when None.
        references: Images that go with the request, which the agent decides how to use.
        marks: Shapes the person drew on the image, which the agent is shown and may pass on.
        mask: An image the image's size, transparent where changes may go, which the agent may pass on.
        version: The version the request is about; the image's file when None.
        frame: For an animation, the frame the request is about.
        resume_session: True to go on in the image's agent's last session, or the ID of an earlier one. A new session
            is told the image's history; one that goes on is told what happened since its last turn.
        image_provider: Where the agent makes its images: `openai`, `chatgpt`, or `elevenlabs`.
        image_model: The image model it makes them with, which has the same ID at every provider that has it. ChatGPT
            chooses its own. The agent's calls to any other model or provider are refused. Of the models that fit what
            is given of these two, the first of the config's `design_image_models` whose provider is set up and that
            makes the image is picked, then the rest in the tool's own order. See `list_image_methods`.
        size, quality, complexity, background, aspect_ratio, resolution, thinking_level: What the person wants the
            image's calls to pass, which the agent is told; its own choice when None. Each only with an image model
            that takes it.
        agent_provider: `codex` or `claude`; the resumed session's, else the first installed, when None.
        model: The agent provider's model; its default when None. See `list_intelligence_models`.
        reasoning_effort: The model's reasoning effort.
        timeout_seconds: How long the agent may work before it is stopped; None for no limit.
        origin: Who asked, such as `app`.
        detach: Run the agent in a process of its own, which goes on when the caller exits.
        intelligence: An agent to use in place of the agent provider's, such as a fake in tests. Not with `detach`.

    Returns:
        The run, once the agent's run is kept. Its `events()` yields what the agent says and the tools it calls,
        `steer()` sends it a message, and `result()` waits for the `ImageResult`. The calls it makes are runs of their
        own, which name it as their `parent`, and `read_image_activity` has them with it.
    """
    picked = design_method.image_model(
        image_provider, image_model, name, _image_provider_setups(), read_config().design_image_models
    )
    return await design.design_image(
        prompt=prompt,
        name=name,
        image_model=picked,
        size=size,
        quality=quality,
        complexity=complexity,
        background=background,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        thinking_level=thinking_level,
        workspace=workspace,
        references=references,
        marks=marks,
        mask=mask,
        version=version,
        frame=frame,
        resume_session=resume_session,
        agent_provider=agent_provider,
        model=model,
        reasoning_effort=reasoning_effort,
        timeout_seconds=timeout_seconds,
        origin=origin,
        detach=detach,
        intelligence=intelligence,
    )


def steer_image(
    name: str,
    message: str,
    workspace: Path | None = None,
    origin: str | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
) -> None:
    """Send a message to the agent working on an image while it works, from any process.

    The process running the agent delivers it within a second or so. `references` are shown to the agent with it, and
    `marks` are drawn on the image's file.
    """
    design_steering.steer_image(name, message, workspace, origin, references, marks)


def preview_openai_image_request(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    mask: Path | None = None,
    version: str | None = None,
    frame: int | None = None,
    model: str | None = None,
    size: tuple[int, int] | None = None,
    quality: OpenAIImageQuality | None = None,
    complexity: OpenAIImageComplexity | None = None,
    background: OpenAIImageBackground | None = None,
    compression: int | None = None,
    frames: int | None = None,
    frame_ms: int | None = None,
    previews: int = 0,
) -> ImageRequestPreview:
    """What `generate_openai_image` would send for the same arguments, without sending it or keeping anything.

    The arguments are checked as a request's are, so what a request would raise for, this raises for. It needs
    neither the openai extra nor a key.

    Returns:
        The prompt as the model receives it, the images in the order they are sent, and each parameter the request
        sets by the name the Images API gives it. On an edit that includes the size worked out from the image.
    """
    return generate.preview_openai_image_request(
        prompt=prompt,
        name=name,
        workspace=workspace,
        references=references,
        marks=marks,
        mask=mask,
        version=version,
        frame=frame,
        model=model,
        size=size,
        quality=quality,
        complexity=complexity,
        background=background,
        compression=compression,
        frames=frames,
        frame_ms=frame_ms,
        previews=previews,
    )


def preview_chatgpt_image_request(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    version: str | None = None,
    transparent: bool = False,
    model: str | None = None,
    reasoning_effort: ReasoningEffort = DEFAULT_CHATGPT_REASONING_EFFORT,
) -> ImageRequestPreview:
    """What `generate_chatgpt_image` would send for the same arguments, without sending it or keeping anything.

    The arguments are checked as a request's are. Whether Codex is installed and signed in with ChatGPT is not, since
    no agent is started.

    Returns:
        The prompt as the image tool receives it, the images in the order they are sent, whether a transparent
        background is asked for, and the Codex model and reasoning effort that would carry the request.
    """
    return chatgpt_image.preview_chatgpt_image_request(
        prompt=prompt,
        name=name,
        workspace=workspace,
        references=references,
        marks=marks,
        version=version,
        transparent=transparent,
        model=model,
        reasoning_effort=reasoning_effort,
    )


def preview_elevenlabs_image_request(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    version: str | None = None,
    frame: int | None = None,
    model: str | None = None,
    aspect_ratio: str | None = None,
    resolution: str | None = None,
    size: tuple[int, int] | None = None,
    quality: str | None = None,
    background: str | None = None,
    thinking_level: str | None = None,
    frames: int | None = None,
    frame_ms: int | None = None,
) -> ImageRequestPreview:
    """What `generate_elevenlabs_image` would send for the same arguments, without sending it or keeping anything.

    The arguments are checked as a request's are. Whether an agent provider is signed in to ElevenLabs is not.

    Returns:
        The prompt as the model receives it, the images in the order they are sent, and each parameter the request
        sets by the name ElevenLabs gives it.
    """
    request = elevenlabs_image.request_of(
        prompt=prompt,
        name=name,
        workspace=workspace,
        references=references,
        marks=marks,
        version=version,
        frame=frame,
        model=model,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        size=size,
        quality=quality,
        background=background,
        thinking_level=thinking_level,
        frames=frames,
        frame_ms=frame_ms,
    )
    return elevenlabs_image.preview_elevenlabs_image_request(request)


async def draw_svg_image(
    prompt: str,
    name: str,
    workspace: Path | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
    canvas: tuple[int, int] | NotGiven = NOT_GIVEN,
    max_bytes: int | NotGiven | None = NOT_GIVEN,
    resume_session: bool | str = False,
    agent_provider: AgentProvider | None = None,
    model: str | None = None,
    reasoning_effort: ReasoningEffort = DEFAULT_REASONING_EFFORT,
    timeout_seconds: int | None = 600,
    origin: str | None = None,
    detach: bool = False,
    intelligence: Intelligence | None = None,
) -> SvgRun:
    """Create or edit an SVG image with an agent that draws it with code. Agentic.

    The agent writes image.py, a script with inline dependencies that writes the SVG, runs it with uv, renders the SVG
    with resvg, looks at the render, and fixes what does not match the request. image.py is kept with the image's data
    and committed with the project, so the drawing can go on changing. Needs uv, and the codex or claude extra.

    Args:
        prompt: What to draw, or what to change.
        name: The image's path in the workspace's images, ending in .svg. A new name creates the image, and one that
            exists edits it, overwriting its file. To redraw another image as an SVG, pass it in `references` under a
            new name.
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images; the working
            directory when None.
        references: Images shown to the agent with the prompt, in any format.
        marks: Shapes drawn on the render the agent is shown, to show what the prompt refers to. The agent is also
            told which named parts of the drawing are under each.
        canvas: The drawing's width and height. The agent is told the budgets, and `check_svg_image` measures them.
            A new drawing defaults to 512 by 512, and an edit keeps the earlier value of each budget left out.
        max_bytes: The largest the SVG file may be; None for no limit.
        resume_session: True to go on in the image's last agent session, so the agent remembers earlier requests, or
            the ID of an earlier session to go on in.
        agent_provider: `codex` or `claude`; the resumed session's, else the first installed, when None.
        model: The agent provider's model; its default when None. See `list_intelligence_models`.
        reasoning_effort: The model's reasoning effort.
        timeout_seconds: How long the agent may work before it is stopped; None for no limit.
        origin: Who asked, such as `app`.
        detach: Run the agent in a process of its own, which goes on when the caller exits.
        intelligence: An agent to use in place of the agent provider's, such as a fake in tests. Not with `detach`.

    Returns:
        The run, once the agent has started. Its `events()` yields each step, including what the agent says and the
        tools it calls, and a `preview` for each render it builds; `steer()` sends the agent a message; `result()`
        waits for the `ImageResult`.
    """
    return await svg_draw.draw_svg_image(
        prompt=prompt,
        name=name,
        workspace=workspace,
        references=references,
        marks=marks,
        canvas=canvas,
        max_bytes=max_bytes,
        resume_session=resume_session,
        agent_provider=agent_provider,
        model=model,
        reasoning_effort=reasoning_effort,
        timeout_seconds=timeout_seconds,
        origin=origin,
        detach=detach,
        intelligence=intelligence,
    )


def steer_svg_image(
    name: str,
    message: str,
    workspace: Path | None = None,
    origin: str | None = None,
    references: list[Path] | None = None,
    marks: list[Mark] | None = None,
) -> None:
    """Send a message to the agent drawing an SVG image while it works, from any process.

    The process running the drawing delivers it within a second or so. `references` are shown to the agent with it,
    and `marks` are drawn on the agent's latest render.
    """
    svg_steering.steer_svg_image(name, message, workspace, origin, references, marks)


def check_svg_image(name: str, workspace: Path | None = None) -> SvgCheck:
    """Measure an SVG image against its budgets: its shapes, colors, bytes, named parts, and what resvg skips.

    It only reports; nothing passes or fails. An SVG the tool did not draw is measured against its own size.
    """
    return svg_check.check_svg_image(name, workspace)


def export_svg_image(
    name: str, output: Path, scale: float = 1, version: str | None = None, workspace: Path | None = None
) -> Path:
    """Render an SVG image, or one of its versions, to a .png, .jpg, or .webp at `scale` times its size.

    A .jpg has no transparency, so what is see-through shows white. Returns the file written.
    """
    return svg_check.export_svg_image(name, output, scale, version, workspace)


def list_images(workspace: Path | None = None) -> ImageListing:
    """Every image in the workspace, in name order, with its versions and how its last run went, and every folder.

    The workspace is the top-level directory of the user's project, the working directory when None, and its images
    are in its `.image-design`. An image file put there by hand is listed too, with no versions until the tool changes
    it. A workspace with no `.image-design` yet lists as empty. Once an image was made through ElevenLabs, the listing
    has the flow it is on and the account's credits, as they were before the last one.
    """
    listing = manage_images.list_images(workspace)
    kept = elevenlabs_flows.kept(listing.data_directory)
    return listing.model_copy(update={"flow": kept.flows[-1] if kept.flows else None, "credits": kept.credits})


def view_image(
    name: str, version: str | None = None, frames_output: Path | None = None, workspace: Path | None = None
) -> ImageView:
    """One image and its versions, with its file or one of its versions frame by frame. A still image has one frame.

    Args:
        name: The image's path in the workspace's images.
        version: The version to view frame by frame, such as v2; the image's file when None.
        frames_output: A folder to write each frame of what is viewed to as a PNG, named `frame-<index>.png`. It is
            made if need be.
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images; the working
            directory when None.

    Returns:
        The image's summary, and in `viewed` the size of what is viewed and its frames in order, each with how long it
        shows. A frame's `index` is what `frame` names in `generate_openai_image`.
    """
    return manage_images.view_image(name, version, frames_output, workspace)


def move_image(name: str, new_name: str, workspace: Path | None = None, numbered: bool = False) -> ImageSummary:
    """Rename an image, or move it to another folder of the workspace's images. It keeps its versions and its history.

    The new name keeps the extension, since moving an image does not convert it. A name that is taken is refused, or
    with `numbered` becomes the first free one of `name (2)`, `name (3)`, and so on, which the summary returned has.
    """
    return manage_images.move_image(name, new_name, workspace, numbered)


def copy_image(name: str, new_name: str, workspace: Path | None = None, numbered: bool = False) -> ImageSummary:
    """Make another image under `new_name`, with a copy of the image's file and of everything kept for it: its
    versions, its runs, and for a drawn SVG its script and sessions. The two are separate images from then on.

    The new name keeps the extension. A name that is taken is refused, or with `numbered` becomes the first free one
    of `name (2)`, `name (3)`, and so on. An image a run is working on is refused until the run ends.
    """
    return manage_images.copy_image(name, new_name, workspace, numbered)


def import_image(
    path: Path, name: str | None = None, workspace: Path | None = None, numbered: bool = False
) -> ImageSummary:
    """Bring an image file from anywhere on this machine into the workspace as a new image, under a name of its own.

    The file is copied and left as it is, and the copy is the image's first version, so a later edit can go back to
    it. A PNG, JPEG, WebP, GIF, or SVG is kept as it is, and any other still image, such as a BMP or TIFF, as a PNG.
    `import_images` brings in many files, or folders of them.

    Args:
        path: The image file to bring in.
        name: The image's path in the workspace's images. It takes the file's own name at their top when None, and
            the file's name in a folder when it ends in a slash, such as `photos/`. A file already in the images under
            that name stays where it is and is kept from then on.
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images; the working
            directory when None.
        numbered: Take the first free one of `name (2)`, `name (3)`, and so on when the name is taken, rather than
            refuse.
    """
    return image_imports.import_image(path, name, workspace, numbered)


def import_images(paths: list[Path], folder: str | None = None, workspace: Path | None = None) -> ImageImports:
    """Bring image files, and folders of them, from anywhere on this machine into the workspace as new images.

    Each is copied and left as it is, and kept as `import_image` keeps it, under its own name, or a numbered one such
    as `cactus (2).png` when that is taken. A folder comes in under its own name with the folders in it. Of its files
    only images come in, and hidden files and folders are left out. A file or folder that cannot come in is refused
    with why, and the rest still come in.

    Args:
        paths: The image files and folders to bring in.
        folder: The folder of the workspace's images to bring them into, made if need be; their top when None.
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images; the working
            directory when None.

    Returns:
        The new images, the folders made, and what was refused, each by its name, with why.
    """
    return image_imports.import_images(paths, folder, workspace)


def add_image_version(
    name: str,
    path: Path | None = None,
    workspace: Path | None = None,
    parent: str | None = None,
    drafts: list[str] | None = None,
) -> ImageSummary:
    """Keep a file as the next version of an image, such as a crop or a merge a script made, or keep a draft, and put
    it in the image's file. The file is copied and left as it is.

    It has to be in the image's format, except that any still image becomes a PNG for a .png. `parent` is the run of
    the image's agent that made it, which the version names; the one the IMAGE_DESIGN_PARENT environment variable names
    when None. `drafts` are the drafts on the image the file was made from, by their run ids, which the version names.
    With no `path`, the one draft in `drafts` is kept as it is, as a version its run made.
    """
    return image_versions.add_image_version(name, path, workspace, parent, drafts)


def delete_image(name: str, workspace: Path | None = None) -> None:
    """Delete an image's file and everything kept for it. A run working on it is stopped first."""
    manage_images.delete_image(name, workspace)


def create_folder(name: str, workspace: Path | None = None, numbered: bool = False) -> str:
    """Make a folder in the workspace's images, and any above it, and return its name. A folder stays until it is
    deleted.

    A name that is taken is refused, or with `numbered` becomes the first free one of `name (2)`, `name (3)`, and so
    on.
    """
    return image_folders.create_folder(name, workspace, numbered)


def move_folder(name: str, new_name: str, workspace: Path | None = None, numbered: bool = False) -> str:
    """Rename a folder, or move it into another, with everything in it, and return its name.
    Its images keep their versions and their history.

    It is refused while a run works on an image in it. A name that is taken is refused, or with `numbered` becomes
    the first free one of `name (2)`, `name (3)`, and so on.
    """
    return image_folders.move_folder(name, new_name, workspace, numbered)


def delete_folder(name: str, workspace: Path | None = None) -> list[str]:
    """Delete every image in a folder as `delete_image` does, then the folder and the folders in it.

    Returns what is left, by paths in the workspace's images: the files in it that are not images, which the tool never
    deletes, so the folder stays to hold them. Empty when the folder is gone.
    """
    return image_folders.delete_folder(name, workspace)


def relink_images(likely: list[str] | None = None, workspace: Path | None = None) -> ImageRelinking:
    """Find the images whose files were moved or renamed outside the tool, and keep each under the name its file has.

    An image is relinked when a file the tool keeps nothing for holds exactly what the image's current version does.
    A file that only has the image's file name, as after it was changed and then moved, is reported as likely and
    left alone.

    Args:
        likely: The images to relink to their likely file as well, by the names they are kept under.
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images; the working
            directory when None.

    Returns:
        What was relinked, what is likely, and the images that still have no file.
    """
    return image_relink.relink_images(likely, workspace)


def list_image_methods() -> ImageMethods:
    """The ways of making an image and the agent that directs the image providers', whether each is set up on this
    machine, and what each takes.

    Set up means what a method needs is installed and, for the OpenAI API, that its key is set. Sign-ins are checked
    when a request is sent, and by `list_image_providers`.
    """
    openai, chatgpt, elevenlabs = openai_method.describe(), chatgpt_method.describe(), elevenlabs_method.describe()
    setups: design_method.ImageProviderSetups = {"openai": openai, "chatgpt": chatgpt, "elevenlabs": elevenlabs}
    design = design_method.describe(setups, read_config().design_image_models)
    svg = svg_method.describe()
    return ImageMethods(openai=openai, chatgpt=chatgpt, elevenlabs=elevenlabs, svg=svg, design=design)


def _image_provider_setups() -> design_method.ImageProviderSetups:
    return {
        "openai": openai_method.describe(),
        "chatgpt": chatgpt_method.describe(),
        "elevenlabs": elevenlabs_method.describe(),
    }


def list_image_providers() -> ImageProviders:
    """Each image provider, and whether an image can be made there from this machine: the OpenAI API with its key,
    ChatGPT with Codex's sign-in, and ElevenLabs with the sign-in of any installed agent provider.

    Each installed agent provider's runtime is started and asked, so it takes a few seconds.
    `ImageProviders.describe` gives it as text.
    """
    return image_providers.list_image_providers(openai_method.describe())


def sign_in_image_provider(
    image_provider: ImageProvider = "elevenlabs", agent_provider: AgentProvider | None = None
) -> AgentProvider:
    """Sign an agent provider in to an image provider, in this process's terminal and the user's browser, and return
    which agent provider it was. Once is enough, for every workspace. Only ElevenLabs is signed in to this way.

    Args:
        image_provider: `elevenlabs`.
        agent_provider: `codex` or `claude`, which keeps the sign-in; the first installed when None.

    Raises:
        ImageDesignError: With reason `mcp-not-signed-in` when it was not signed in.
    """
    return image_providers.sign_in_image_provider(image_provider, agent_provider)


def read_config() -> ImageDesignConfig:
    """The person's defaults for the tool, the same in every workspace: what `config_path` keeps, and the tool's own
    defaults for anything it does not.

    Raises `ImageDesignError` when the file is there but cannot be read or is not valid, rather than going by defaults
    the person did not set.
    """
    return config_module.read_config(config_module.config_path())


def update_config(design_image_models: list[ImageModelChoice | str] | None = None) -> ImageDesignConfig:
    """Change the person's defaults for the tool, leaving those not given as they are, and return them all as kept.

    Args:
        design_image_models: The image models `design_image` picks from, in order, when it is given none: each an
            `ImageModelChoice`, or its text, such as `elevenlabs/muse-image-2` or `chatgpt`. The first whose provider
            is set up and that makes the image's format is picked. Those left out follow in the tool's own order, so an
            empty list goes back to that order.
    """
    return config_module.update_config(config_module.config_path(), design_image_models)


def config_path() -> Path:
    """Where the config is kept: `config.json` in `image-design` in the user's config folder. That is `%APPDATA%` on
    Windows, `~/Library/Application Support` on macOS, and `$XDG_CONFIG_HOME` or `~/.config` on Linux."""
    return config_module.config_path()


def openai_api_key_status() -> OpenAIKeyStatus:
    """Where the OpenAI API key that `generate_openai_image` is billed to comes from, without the key itself.

    The `OPENAI_API_KEY` environment variable wins. Without it, the key saved with `save_openai_api_key` is used.
    """
    return openai_key.status()


def save_openai_api_key(key: str) -> None:
    """Keep an OpenAI API key in the platform's credential store, for when the environment has none.

    That is Windows Credential Manager, the macOS Keychain, or the Secret Service on Linux. The key is written to no
    file of the tool. Raises `ImageDesignError` when the machine has no such store.
    """
    openai_key.save(key)


def clear_openai_api_key() -> None:
    """Forget the OpenAI API key saved with `save_openai_api_key`, if there is one."""
    openai_key.clear()


def restore_image_version(name: str, version: str, workspace: Path | None = None) -> ImageSummary:
    """Put an earlier version of an image back in its file, keeping the file first if it was changed by hand.

    For an SVG the tool drew, the version's image.py goes back in place too.
    """
    return manage_images.restore_image_version(name, version, workspace)


def read_image_activity(name: str, workspace: Path | None = None, after: str | None = None) -> ImageActivity:
    """The history of an image: each run's request, what its agent did, and how it ended, as the run's events.

    Pass the `cursor` of an earlier call as `after` to get only what happened since.
    """
    return image_activity.read_image_activity(name, workspace, after)


def cancel_image(name: str, workspace: Path | None = None) -> None:
    """Stop the run working on an image, from any process."""
    manage_images.cancel_image(name, workspace)


def stopped_by_signals(run: ImageRun) -> AbstractContextManager[None]:
    """While in the block, stop the run on every signal that ends this process, such as Ctrl+C or its console closing.

    For a process that waits on a run it started, so nothing the run started outlives it. Each signal's handler is put
    back after.
    """
    return runs.stopped_by_signals(run)


def load_manifest() -> Manifest:
    """The tool's manifest as structured data, read from the SMART_TOOL.md shipped inside the package."""
    return manifest.load_manifest()


def skill(capability: str | None = None) -> str:
    """The tool's skill, or the named capability's own skill, wrapped so a reader knows where the tool's files are."""
    return skill_module.skill(capability)


def version() -> str:
    """The installed package's version, from its metadata."""
    return skill_module.version()


def app_server(workspace: Path | None = None) -> AppServer:
    """The app's MCP server: the tool that opens the app, the tools its view calls, and the view as an MCP App.

    Serve `AppServer.server` over any MCP transport. `AppServer.open` serves the browser host page, which renders the
    view for agents that cannot embed it and reaches the same server at its own `/mcp`. `AppServer.close` stops it.

    The app shows the images in `AppServer.workspace`, which the person switches in the app and `open_app` can switch,
    and `AppServer.show` or `open_app` brings an image up in it. How the person set up the app, such as its theme and
    pane sizes, is theirs in every workspace, kept in `app-settings.json` in their config directory, with the
    workspaces opened in the app, newest first, in `app-workspaces.json` beside it. What they last picked for a
    workspace's images is kept in `app/app.json` in its data directory. Its settings list the agent providers and how
    each is signed in. When the Windows app started this process, the view also shows and changes what it keeps, its
    updates, and its Agent Skill, through it; where it listens is taken out of this process's environment here, so
    nothing the app starts, such as a run's agent, can reach it.

    Args:
        workspace: The top-level directory of the user's project, whose `.image-design` holds the images the app
            shows. When omitted, the one opened last that is still a folder, or none until one is picked in the app.
    """
    return app_server_module.AppServer(
        skill_module.DISTRIBUTION,
        version(),
        workspace,
        app_showing.ImageCallbacks(
            list_images=list_images,
            view_image=view_image,
            move_image=move_image,
            copy_image=copy_image,
            import_image=import_image,
            import_images=import_images,
            delete_image=delete_image,
            create_folder=create_folder,
            move_folder=move_folder,
            delete_folder=delete_folder,
            relink_images=relink_images,
            restore_image_version=restore_image_version,
            read_image_activity=read_image_activity,
            cancel_image=cancel_image,
        ),
        app_showing.GenerationCallbacks(
            list_image_methods=list_image_methods,
            generate_openai_image=generate_openai_image,
            generate_chatgpt_image=generate_chatgpt_image,
            generate_elevenlabs_image=generate_elevenlabs_image,
            preview_openai_image_request=preview_openai_image_request,
            preview_chatgpt_image_request=preview_chatgpt_image_request,
            preview_elevenlabs_image_request=preview_elevenlabs_image_request,
            draw_svg_image=draw_svg_image,
            steer_svg_image=steer_svg_image,
            design_image=design_image,
            steer_image=steer_image,
            export_svg_image=export_svg_image,
        ),
        app_showing.ProviderCallbacks(
            openai_api_key_status=openai_api_key_status,
            save_openai_api_key=save_openai_api_key,
            clear_openai_api_key=clear_openai_api_key,
            read_config=read_config,
            update_config=update_config,
            list_image_providers=list_image_providers,
            sign_in_elevenlabs=app_sign_in.sign_in_in_window,
            list_agent_providers=list_agent_providers,
        ),
        app_showing.PlatformCallbacks(
            choose_files=app_folders.choose_files,
            choose_folder=app_folders.choose_folder,
            choose_save_path=app_folders.choose_save_path,
            show_in_file_manager=app_folders.show_in_file_manager,
            ask_secret=app_folders.ask_secret,
            settings_path=app_settings.settings_path(),
            workspaces_path=app_workspaces.workspaces_path(),
            windows_app=app_windows_app.take_address(),
        ),
    )


def app_view() -> str:
    """The app's view, an MCP App: the HTML a host renders inline, and the one the browser host page renders."""
    return app_module.view()


@overload
def list_intelligence_models(structured: Literal[False] = False) -> str: ...


@overload
def list_intelligence_models(structured: Literal[True]) -> IntelligenceModels: ...


def list_intelligence_models(structured: bool = False) -> str | IntelligenceModels:
    """The AI models to pick from for an agentic capability.

    The models are those of the installed agent providers; a capability also takes any other model its agent provider
    knows by name.

    Args:
        structured: Return `IntelligenceModels` instead of the text, for code that reads the fields.

    Returns:
        By default, text for an agent to read: the default as the flags to pass, then one model per line.
    """
    listing = intelligence_models.list_intelligence_models()
    return listing if structured else intelligence_models.describe(listing)


def list_agent_providers() -> AgentProviders:
    """Each agent provider the agentic capabilities run through, whether it is installed, and whether and how it is
    signed in, in `AGENT_PROVIDERS` order.

    Each installed one's runtime is started and asked, as a run's preflight asks it, so the answer is the one a run
    gets. That takes a second or two. How it is signed in is in the runtime's own words, and never the account's
    email. `AgentProviders.describe` gives it as text.
    """
    return agent_providers.list_agent_providers()
