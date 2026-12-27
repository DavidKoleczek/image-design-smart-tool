"""Skill: what the tool tells an agent that has decided to drive it."""

from importlib.metadata import metadata
from importlib.metadata import version as distribution_version
from pathlib import Path

from image_design.core.manifest import MANIFEST_PATH, load_manifest
from image_design.schemas import Capability, ImageDesignError, ManifestRequirement

DISTRIBUTION = "image-design"

# One table drives the skill's capability list, so it cannot drift from what the CLI exposes.
# Every capability added to the library gets a row here, naming the capability's own skill:
# the Markdown in its folder's skills, at `capabilities/<name>/skills/skill_<capability>.md`.
CAPABILITIES = (
    Capability(
        "design-image",
        "Create or edit an image with an agent that writes the image calls and makes them.",
        model_backed=True,
        skill="capabilities/design_image/skills/skill_design_image.md",
    ),
    Capability(
        "steer-image",
        "Send a message to the agent working on an image while it works.",
        model_backed=False,
        skill="capabilities/design_image/skills/skill_steer_image.md",
    ),
    Capability(
        "generate-openai-image",
        "Create or edit an image with an OpenAI image model through the Images API.",
        model_backed=True,
        skill="capabilities/openai_image/skills/skill_generate_openai_image.md",
    ),
    Capability(
        "generate-chatgpt-image",
        "Create or edit an image with the image generation built into Codex, on a ChatGPT plan.",
        model_backed=True,
        skill="capabilities/chatgpt_image/skills/skill_generate_chatgpt_image.md",
    ),
    Capability(
        "generate-elevenlabs-image",
        "Create or edit an image with GPT Image, Nano Banana, or Muse Image through ElevenLabs, on its credits.",
        model_backed=True,
        skill="capabilities/elevenlabs_image/skills/skill_generate_elevenlabs_image.md",
    ),
    Capability(
        "draw-svg-image",
        "Create or edit an SVG image with an agent that draws it with code.",
        model_backed=True,
        skill="capabilities/svg_image/skills/skill_draw_svg_image.md",
    ),
    Capability(
        "steer-svg-image",
        "Send a message to the agent drawing an SVG image while it works.",
        model_backed=False,
        skill="capabilities/svg_image/skills/skill_steer_svg_image.md",
    ),
    Capability(
        "check-svg-image",
        "Measure an SVG image against its budgets.",
        model_backed=False,
        skill="capabilities/svg_image/skills/skill_check_svg_image.md",
    ),
    Capability(
        "export-svg-image",
        "Render an SVG image to a .png, .jpg, or .webp file.",
        model_backed=False,
        skill="capabilities/svg_image/skills/skill_export_svg_image.md",
    ),
    Capability(
        "list-images",
        "List the images in the workspace, with their versions and how their last runs went.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_list_images.md",
    ),
    Capability(
        "view-image",
        "Show one image and its versions, its frames and how long each shows, and write the frames out as PNGs.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_view_image.md",
    ),
    Capability(
        "move-image",
        "Rename an image, or move it to another folder.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_move_image.md",
    ),
    Capability(
        "copy-image",
        "Copy an image with its versions and its history.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_copy_image.md",
    ),
    Capability(
        "import-image",
        "Bring an image file from anywhere on this machine into the workspace as a new image, under a name of its own.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_import_image.md",
    ),
    Capability(
        "import-images",
        "Bring image files, and folders of them, from anywhere on this machine into the workspace as new images.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_import_images.md",
    ),
    Capability(
        "delete-image",
        "Delete an image's file and everything kept for it.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_delete_image.md",
    ),
    Capability(
        "create-folder",
        "Make a folder for images.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_create_folder.md",
    ),
    Capability(
        "move-folder",
        "Rename a folder, or move it into another, with everything in it.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_move_folder.md",
    ),
    Capability(
        "delete-folder",
        "Delete a folder and the images in it.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_delete_folder.md",
    ),
    Capability(
        "relink-images",
        "Find the images whose files were moved outside the tool, and keep each where its file is.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_relink_images.md",
    ),
    Capability(
        "list-image-methods",
        "List the ways of making an image, whether each is set up here, and what each takes.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_list_image_methods.md",
    ),
    Capability(
        "list-image-providers",
        "Say which image providers an image can be made at from here, and how to set up the others.",
        model_backed=False,
        skill="capabilities/image_providers/skills/skill_list_image_providers.md",
    ),
    Capability(
        "sign-in-image-provider",
        "Sign in to ElevenLabs in a browser, once for every workspace.",
        model_backed=False,
        skill="capabilities/image_providers/skills/skill_sign_in_image_provider.md",
    ),
    Capability(
        "config",
        "Show or change your defaults for the tool, such as the order design-image picks an image model in.",
        model_backed=False,
        skill="capabilities/config/skills/skill_config.md",
    ),
    Capability(
        "restore-image-version",
        "Put an earlier version of an image back in its file.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_restore_image_version.md",
    ),
    Capability(
        "add-image-version",
        "Keep a file, such as a crop a script made, as the next version of an image.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_add_image_version.md",
    ),
    Capability(
        "cancel-image",
        "Stop the run working on an image.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_cancel_image.md",
    ),
    Capability(
        "read-image-activity",
        "Read the history of an image: each request, what its agent did, and how each run ended.",
        model_backed=False,
        skill="capabilities/manage_images/skills/skill_read_image_activity.md",
    ),
    Capability(
        "app",
        "Serve the app in a browser page on this machine.",
        model_backed=False,
        skill="capabilities/app/skills/skill_app.md",
    ),
    Capability(
        "mcp",
        "Serve the app over stdio as an MCP App, so a session can show it inline or in a browser.",
        model_backed=False,
        skill="adapters/skills/skill_mcp.md",
    ),
    Capability(
        "manifest", "Print the tool's manifest as JSON.", model_backed=False, skill="core/skills/skill_manifest.md"
    ),
    Capability(
        "list-intelligence-models",
        "List the models and reasoning efforts for agentic capabilities.",
        model_backed=False,
        skill="capabilities/intelligence_models/skills/skill_list_intelligence_models.md",
    ),
    Capability(
        "list-agent-providers",
        "List the agent providers agentic capabilities run through: installed, signed in, and how.",
        model_backed=False,
        skill="capabilities/agent_providers/skills/skill_list_agent_providers.md",
    ),
)

# Paths relative to the skill directory. Both ship inside the package, so both resolve after installation.
SKILL_RESOURCES = ("SMART_TOOL.md", "lib.py")


def skill_directory() -> Path:
    """The installed package root, resolved at runtime, where the tool's own files live."""
    return MANIFEST_PATH.parent.resolve()


def version() -> str:
    """The installed package's version, from its metadata."""
    return distribution_version(DISTRIBUTION)


def repository_url() -> str | None:
    """The tool's canonical source, from the package metadata, or None when the package declares none."""
    for entry in metadata(DISTRIBUTION).get_all("Project-URL") or []:
        label, _, url = str(entry).partition(",")
        if label.strip().lower() == "repository":
            return url.strip()
    return None


def capability(name: str) -> Capability:
    """The capability that answers to `name`, as the skill and the CLI both present it."""
    for entry in CAPABILITIES:
        if entry.name == name:
            return entry
    known = ", ".join(entry.name for entry in CAPABILITIES)
    raise ImageDesignError(f"'{name}' is not a capability of this tool. The capabilities are: {known}.")


def skill_resources() -> list[str]:
    """The files the skill lists, as paths relative to the skill directory."""
    return _installed(SKILL_RESOURCES)


def capability_skill_resources(name: str) -> list[str]:
    """The files a capability's skill lists, as paths relative to the skill directory."""
    return _installed(capability(name).resources)


def skill(capability: str | None = None) -> str:
    """The tool's skill, or one capability's skill when named."""
    if capability is None:
        return _tool_skill()
    return _capability_skill(capability)


def _tool_skill() -> str:
    """The tool's skill: the manifest body, its prerequisites, the capability list, and where the tool's files are."""
    manifest = load_manifest()
    body = [
        manifest.body,
        "",
        *_prerequisites(manifest.requires),
        "## Capabilities",
        "",
        f"Each has its own skill: `{manifest.name} <capability> --help`.",
        "",
    ]
    for entry in CAPABILITIES:
        kind = "model-backed" if entry.model_backed else "deterministic"
        body.append(f"- `{entry.name}` [{kind}] -- {entry.summary}")
    return _document(manifest.name, [], manifest.name, body, skill_resources())


def _prerequisites(requires: list[ManifestRequirement]) -> list[str]:
    """The manifest's `requires` as a section of the skill, so prerequisites are written once, in the frontmatter."""
    if not requires:
        return []
    lines = ["## Prerequisites", ""]
    for requirement in requires:
        optional = " (optional)" if requirement.optional else ""
        lines.append(f"- `{requirement.name}`{optional}: {requirement.purpose} See {requirement.install}")
    return [*lines, ""]


def _capability_skill(name: str) -> str:
    """One capability's skill: the same shape as the tool's, scoped to what it takes, returns, and fails on."""
    entry = capability(name)
    tool = load_manifest().name
    # The body and the resources are checked together, so neither can name a file the package does not ship.
    body_path, *resources = _installed((entry.skill, *entry.resources))
    kind = "Model-backed." if entry.model_backed else "Deterministic."
    body = [kind, "", (skill_directory() / body_path).read_text(encoding="utf-8").strip()]
    return _document(
        f"{tool} {entry.name}",
        [f"Part of `{tool}`; `{tool} --help` is the tool's skill."],
        f"{tool} {entry.name}",
        body,
        resources,
    )


def _document(name: str, header: list[str], heading: str, body: list[str], resources: list[str]) -> str:
    """Render one skill, so the tool's and a capability's cannot drift apart in shape."""
    repository = repository_url()
    lines = [f'<skill_content name="{name}">', f"Skill directory: {skill_directory()}"]
    # A caller that can run the tool cannot always read its files, so the canonical source stands in for them.
    if repository:
        lines.append(f"Repository: {repository}")
    lines.append(f"Version: {version()}")
    lines.append("Relative paths in this skill are relative to the skill directory.")
    lines += header
    lines += ["", f"# {heading}", "", *body]
    if resources:
        lines += ["", "<skill_resources>"]
        lines += [f"  <file>{path}</file>" for path in resources]
        lines.append("</skill_resources>")
    lines.append("</skill_content>")
    return "\n".join(lines)


def _installed(paths: tuple[str, ...]) -> list[str]:
    """The given paths, checked against the installed package so a skill can never name a file that is not there."""
    root = skill_directory()
    missing = [path for path in paths if not (root / path).is_file()]
    if missing:
        raise ImageDesignError(
            f"The skill names files that are not in the installed package: {', '.join(missing)}. "
            f"Ship them under {root} or drop them from the skill."
        )
    return list(paths)
