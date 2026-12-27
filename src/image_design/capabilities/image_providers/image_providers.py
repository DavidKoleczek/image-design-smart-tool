"""The services that make the tool's images, and whether each can be reached from this machine."""

from concurrent.futures import ThreadPoolExecutor

from image_design.intelligence.interface import (
    agent_signed_in_with,
    installed,
    mcp_sign_in,
    mcp_signed_in,
    not_signed_in,
    resolve_agent_provider,
    sign_in_to_mcp,
)
from image_design.schemas import (
    AGENT_PROVIDERS,
    AgentProvider,
    ImageDesignError,
    ImageMethodSetup,
    ImageProvider,
    ImageProviders,
    ImageProviderSignIn,
    ImageProviderStatus,
)
from image_design.shared.elevenlabs import ELEVENLABS

CHATGPT_SIGN_IN = "codex login"
CHATGPT = "ChatGPT"


def list_image_providers(openai: ImageMethodSetup) -> ImageProviders:
    """Ask each installed agent provider's runtime, all at once, how it stands with the providers it reaches."""
    providers = [provider for provider in AGENT_PROVIDERS if installed(provider)]
    with ThreadPoolExecutor(len(AGENT_PROVIDERS) + 1) as pool:
        chatgpt = pool.submit(_chatgpt)
        elevenlabs = list(pool.map(_elevenlabs, providers))
    return ImageProviders(
        image_providers=[
            ImageProviderStatus(image_provider="openai", ready=openai.ready, problem=openai.problem),
            _reached("chatgpt", [chatgpt.result()]),
            _reached("elevenlabs", elevenlabs),
        ]
    )


def sign_in_image_provider(image_provider: ImageProvider, agent_provider: AgentProvider | None) -> AgentProvider:
    """Sign the agent provider in to the image provider in a browser, and return which agent provider it was."""
    if image_provider != "elevenlabs":
        how = f"Run `{CHATGPT_SIGN_IN}`" if image_provider == "chatgpt" else "Set OPENAI_API_KEY"
        raise ImageDesignError(f"{image_provider} has no sign-in of the tool's own. {how} instead.", "invalid-request")
    provider = resolve_agent_provider(agent_provider)
    sign_in_to_mcp(provider, ELEVENLABS)
    if not mcp_signed_in(provider, ELEVENLABS):
        raise not_signed_in(provider, ELEVENLABS)
    return provider


def _reached(image_provider: ImageProvider, sign_ins: list[ImageProviderSignIn]) -> ImageProviderStatus:
    ready = any(each.signed_in for each in sign_ins)
    commands = " or ".join(f"`{each.sign_in}`" for each in sign_ins)
    problem = f"Sign in once in a terminal with {commands}." if sign_ins else _no_agent_provider()
    return ImageProviderStatus(
        image_provider=image_provider, ready=ready, problem=None if ready else problem, sign_ins=sign_ins
    )


def _no_agent_provider() -> str | None:
    try:
        resolve_agent_provider()
    except ImageDesignError as error:
        return str(error)
    return None


def _chatgpt() -> ImageProviderSignIn:
    try:
        resolve_agent_provider("codex")
        how = agent_signed_in_with("codex")
    except ImageDesignError as error:
        how, problem = None, str(error)
    else:
        problem = None if how == CHATGPT else f"Codex is signed in with {how}. Sign in with ChatGPT."
    return ImageProviderSignIn(
        agent_provider="codex", signed_in=how == CHATGPT, sign_in=CHATGPT_SIGN_IN, problem=problem
    )


def _elevenlabs(agent_provider: AgentProvider) -> ImageProviderSignIn:
    try:
        signed_in, problem = mcp_signed_in(agent_provider, ELEVENLABS), None
    except ImageDesignError as error:
        signed_in, problem = False, str(error)
    command = mcp_sign_in(agent_provider, ELEVENLABS)
    return ImageProviderSignIn(agent_provider=agent_provider, signed_in=signed_in, sign_in=command, problem=problem)
