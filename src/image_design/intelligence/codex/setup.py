"""Configuration, workspace, thread and turn options, and strict output schemas for Codex."""

import json
from pathlib import Path
from typing import Any

from openai_codex import ApprovalMode, CodexConfig, Sandbox
from openai_codex.types import ReasoningEffort, ReasoningSummary

from image_design.intelligence.interface import agent_environment, state_directory
from image_design.intelligence.schemas import AgentRequest, McpServer
from image_design.intelligence.submission import submission_problem

TELEMETRY_OFF = ("analytics.enabled=false", 'otel.metrics_exporter="none"', "feedback.enabled=false")
# A run that may make images signs in only with ChatGPT, so its images count against the ChatGPT plan and are never
# billed to an API key. Codex reads an empty key as none.
CHATGPT_ONLY = ('forced_login_method="chatgpt"', 'model_provider="openai"')
NO_API_KEYS = {"OPENAI_API_KEY": "", "CODEX_API_KEY": ""}
# What a run without a workspace turns off, so it has no tools but those the request asks for.
NO_TOOL_FEATURES = {"shell_tool": False, "unified_exec": False, "apps": False, "multi_agent": False, "memories": False}
NO_TOOL_CONFIG = {"web_search": "disabled", "include_apps_instructions": False, "include_environment_context": False}
# Without it the runtime leaves reasoning summaries out, and they are what the activity shows of reasoning.
SUMMARY = ReasoningSummary.model_validate("detailed")
# A run given skills of its own goes without the ones bundled with Codex, such as imagegen, which points at an image
# tool the run may not have.
NO_BUNDLED_SKILLS = ("skills.bundled.enabled=false",)
# Keywords whose values are schemas, by how they hold them; walking only these leaves instance data such as
# `default` and `enum` untouched.
SUBSCHEMA_KEYWORDS = {"items", "additionalProperties", "not", "if", "then", "else", "contains"}
SUBSCHEMA_LIST_KEYWORDS = {"anyOf", "oneOf", "allOf", "prefixItems"}
SUBSCHEMA_MAP_KEYWORDS = {"properties", "patternProperties", "$defs", "definitions"}


def codex_config(request: AgentRequest) -> CodexConfig:
    """The configuration one run's Codex runtime starts with. Its commands inherit the runtime's environment."""
    environment = agent_environment(request)
    overrides = TELEMETRY_OFF + (NO_BUNDLED_SKILLS if request.skill_directories else ())
    if request.generated_images is None:
        return CodexConfig(config_overrides=overrides, env=environment or None)
    return CodexConfig(config_overrides=overrides + CHATGPT_ONLY, env={**environment, **NO_API_KEYS})


def workspace(request: AgentRequest) -> Path:
    """Where the agent works: the request's workspace, else one fixed directory that is never the caller's."""
    if request.workspace is not None:
        return request.workspace.path.resolve()
    directory = state_directory("codex")
    directory.mkdir(parents=True, exist_ok=True)
    return directory.resolve()


def thread_options(request: AgentRequest) -> dict[str, Any]:
    """The options one run's Codex thread starts or resumes with."""
    cwd = workspace(request)
    config: dict[str, Any] = {
        "model_reasoning_summary": "detailed",
        # Otherwise a writable thread in an untrusted project records it as trusted in ~/.codex/config.toml.
        "projects": {str(cwd): {"trust_level": "trusted"}},
    }
    features = {"image_generation": request.generated_images is not None}
    if request.workspace is None:
        features |= NO_TOOL_FEATURES
        config |= NO_TOOL_CONFIG
    config["features"] = features
    return {
        "cwd": str(cwd),
        "model": request.model,
        # The shell and file tools are not sandboxed to the workspace; the caller's prompt bounds the agent and
        # the caller validates before anything the agent wrote is kept. Nothing asks for approval, as no one is
        # there to give it.
        "sandbox": Sandbox.full_access,
        "approval_mode": ApprovalMode.deny_all,
        "config": config,
    }


def turn_options(request: AgentRequest) -> dict[str, Any]:
    """The options each turn of a Codex run starts with."""
    options: dict[str, Any] = {"summary": SUMMARY}
    if request.reasoning_effort is not None:
        options["effort"] = ReasoningEffort(request.reasoning_effort)
    if request.output_schema is not None:
        options["output_schema"] = to_strict(request.output_schema)
    return options


def parse_answer(text: str, schema: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """The final message as output conforming to `schema`, or why it is not acceptable."""
    try:
        answer = json.loads(text)
    except json.JSONDecodeError as error:
        return None, f"the final message is not JSON ({error.msg})"
    if not isinstance(answer, dict):
        return None, "the final message is not a JSON object"
    answer = without_added_nulls(answer, schema, schema)
    problem = submission_problem(answer, schema)
    return (answer, None) if problem is None else (None, problem)


def to_strict(schema: dict[str, Any]) -> dict[str, Any]:
    """`schema` in the form the API enforces: every property required, no others allowed.

    A property that was optional becomes nullable instead, so the model can still leave it out by answering null;
    `without_added_nulls` maps those nulls back to absent keys.
    """
    strict: dict[str, Any] = {}
    for keyword, value in schema.items():
        if keyword in SUBSCHEMA_KEYWORDS and isinstance(value, dict):
            strict[keyword] = to_strict(value)
        elif keyword in SUBSCHEMA_LIST_KEYWORDS and isinstance(value, list):
            strict[keyword] = [to_strict(item) if isinstance(item, dict) else item for item in value]
        elif keyword in SUBSCHEMA_MAP_KEYWORDS and isinstance(value, dict):
            strict[keyword] = {
                name: to_strict(item) if isinstance(item, dict) else item for name, item in value.items()
            }
        else:
            strict[keyword] = value
    if strict.get("type") == "object" or "properties" in strict:
        properties: dict[str, Any] = strict.get("properties", {})
        required = set(strict.get("required", []))
        strict["properties"] = {
            name: item if name in required else _nullable(item) for name, item in properties.items()
        }
        strict["required"] = list(properties)
        strict["additionalProperties"] = False
    return strict


def without_added_nulls(value: Any, schema: dict[str, Any], root: dict[str, Any]) -> Any:
    """`value` without the nulls `to_strict` let the model give for properties `schema` leaves optional."""
    if "$ref" in schema:
        schema = _resolve(root, schema["$ref"])
    if isinstance(value, dict):
        properties: dict[str, Any] = schema.get("properties", {})
        required = set(schema.get("required", []))
        return {
            name: without_added_nulls(item, properties.get(name, {}), root)
            for name, item in value.items()
            if item is not None or name not in properties or name in required
        }
    if isinstance(value, list):
        items = schema.get("items", {})
        return [without_added_nulls(item, items if isinstance(items, dict) else {}, root) for item in value]
    return value


def _nullable(schema: Any) -> dict[str, Any]:
    if isinstance(schema, dict) and {"type": "null"} in schema.get("anyOf", []):
        return schema
    return {"anyOf": [schema, {"type": "null"}]}


def _resolve(root: dict[str, Any], reference: str) -> dict[str, Any]:
    node: Any = root
    for part in reference.removeprefix("#/").split("/"):
        node = node[part]
    return node


def _server_overrides(server: McpServer) -> tuple[str, ...]:
    """The server as Codex's config takes it, over the person's own settings for one of that name. Its tools run
    without asking, as nobody is there to approve them."""
    key = f"mcp_servers.{server.name}"
    # JSON's strings are TOML's too.
    return (
        f"{key}.url={json.dumps(server.url)}",
        f"{key}.enabled=true",
        f'{key}.default_tools_approval_mode="approve"',
    )
