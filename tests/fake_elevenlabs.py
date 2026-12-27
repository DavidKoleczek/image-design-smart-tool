"""ElevenLabs faked: its MCP server, which answers in the shapes the real one does, and the storage it uploads to and
serves images from."""

import asyncio
from collections.abc import AsyncGenerator
import contextlib
import copy
import json
from typing import Any

from fake_openai import picture

from image_design.intelligence.interface import McpCall, mcp_answer
from image_design.intelligence.schemas import McpServer
from image_design.schemas import AgentProvider, ImageDesignError

CREDITS = 30.3
USED = 1200
LIMIT = 100_000
RESETS = 1_798_761_600  # 2027-01-01
SIZE = (1024, 768)


class FakeElevenLabs:
    """ElevenLabs's MCP server and the account behind it. Ids count up from 1: FLOW1, NODE1, ASSET1, IMAGE1."""

    def __init__(self) -> None:
        # Each flow's nodes by their ids. A generation node has its `images`, the ids of the nodes that feed it.
        self.flows: dict[str, dict[str, dict[str, Any]]] = {}
        self.names: list[str] = []
        self.uploads: dict[str, bytes] = {}
        # What every image is once it was asked about as often as it takes to make.
        self.status = "completed"
        self.checks_to_make = 2
        # Whether the sign-in may read the account's credits.
        self.counts = True
        # The agent providers with no sign-in.
        self.signed_out: set[AgentProvider] = set()
        self.agent_providers: list[AgentProvider] = []
        self.asked: list[tuple[str, dict[str, Any]]] = []
        # What each run sent, as it was when it started: the node's model, prompt, and parameters, and its images.
        self.runs: list[dict[str, Any]] = []
        self._checks: dict[str, int] = {}
        self._made: dict[str, int] = {}

    @contextlib.asynccontextmanager
    async def connection(self, agent_provider: AgentProvider, server: McpServer) -> AsyncGenerator[McpCall]:
        self.agent_providers.append(agent_provider)
        if agent_provider in self.signed_out:
            raise ImageDesignError(f"{agent_provider} is not signed in.", "mcp-not-signed-in")

        async def call(tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
            self.asked.append((tool, copy.deepcopy(arguments)))
            # Others go on while the server answers.
            await asyncio.sleep(0)
            try:
                return copy.deepcopy(getattr(self, f"_{tool}")(**arguments))
            except LookupError as error:
                return mcp_answer(server, tool, json.dumps({"error": error.args[0]}), failed=True)

        yield call

    def put(self, url: str, content: bytes, media_type: str) -> None:
        self.uploads[url.rsplit("/", 1)[-1]] = content

    def get(self, links: list[str]) -> bytes:
        number = int(links[0].rsplit("/", 1)[-1])
        sent = self.runs[number - 1]["parameters"]
        if sent.get("output_format") == "gif":
            fields = {"frame_count": sent["frame_count"], "frame_duration_ms": sent["frame_duration_ms"]}
            return picture(64, 64, "red", "gif", fields)
        width, height = sent.get("custom_width") or SIZE[0], sent.get("custom_height") or SIZE[1]
        # Not a PNG, as some models answer, so the tool has to make it one.
        return picture(width, height, "red", "webp" if number % 2 else "png")

    def _new(self, kind: str) -> str:
        self._made[kind] = self._made.get(kind, 0) + 1
        return f"{kind}{self._made[kind]}"

    def _flow(self, flow_id: str) -> dict[str, dict[str, Any]]:
        if flow_id not in self.flows:
            raise LookupError(f"Flow '{flow_id}' was not found. Call creative_list_flows for valid flow ids.")
        return self.flows[flow_id]

    def _node(self, flow_id: str, node_id: str) -> dict[str, Any]:
        flow = self._flow(flow_id)
        if node_id not in flow:
            raise LookupError(f"Node '{node_id}' not found. Call creative_get_flow for valid node ids.")
        return flow[node_id]

    def _account_get_usage(self) -> dict[str, Any]:
        if not self.counts:
            raise LookupError("Missing the permission user_read.")
        used = USED + int(CREDITS * len(self.runs))
        return {"character_count": used, "character_limit": LIMIT, "next_character_count_reset_unix": RESETS}

    def _creative_create_asset_upload(self, name: str, mime_type: str, file_size: int) -> dict[str, Any]:
        asset = self._new("ASSET")
        return {"asset_id": asset, "upload_url": f"https://elevenlabsusercontent.com/upload/{asset}"}

    def _creative_finalize_asset_upload(self, asset_id: str) -> dict[str, Any]:
        if asset_id not in self.uploads:
            raise LookupError(f"Nothing was uploaded for {asset_id}.")
        return {"asset_id": asset_id, "status": "ready"}

    def _creative_create_flow(self, name: str) -> dict[str, Any]:
        flow = self._new("FLOW")
        self.flows[flow] = {}
        self.names.append(name)
        return {"flow_id": flow, "flow_created": True}

    def _creative_get_flow_node(self, flow_id: str, node_id: str) -> dict[str, Any]:
        node = self._node(flow_id, node_id)
        fed = [{"id": each, "label": "Static image asset"} for each in node["images"]]
        return {
            "node_id": node_id,
            "input_ports": [{"key": "prompt", "connected_to": []}, {"key": "images", "connected_to": fed}],
        }

    def _creative_add_flow_asset_node(self, flow_id: str, modality: str, content_asset_id: str) -> dict[str, Any]:
        node = self._new("NODE")
        self._flow(flow_id)[node] = {"asset": content_asset_id}
        return {"success": True, "node_ids": [node]}

    def _creative_add_flow_node(
        self,
        flow_id: str,
        node_type: str,
        model_id: str,
        prompt: str,
        label: str,
        model_parameters: dict[str, Any],
        connect_from: list[str] | None = None,
    ) -> dict[str, Any]:
        flow, node = self._flow(flow_id), self._new("NODE")
        flow[node] = {
            "label": label,
            "model": model_id,
            "prompt": prompt,
            "parameters": model_parameters,
            "images": connect_from or [],
        }
        return {"success": True, "node_ids": [node]}

    def _creative_update_node(
        self,
        flow_id: str,
        node_id: str,
        content_asset_id: str | None = None,
        label: str | None = None,
        prompt: str | None = None,
        model_id: str | None = None,
        model_parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        node = self._node(flow_id, node_id)
        if content_asset_id is not None:
            node["asset"] = content_asset_id
        else:
            node.update(label=label, model=model_id, prompt=prompt, parameters=model_parameters)
        return {"success": True}

    def _creative_connect_flow_nodes(self, flow_id: str, edges: list[dict[str, str]]) -> dict[str, Any]:
        for edge in edges:
            self._node(flow_id, edge["target_node_id"])["images"].append(edge["source_node_id"])
        return {"success": True}

    def _creative_disconnect_flow_nodes(self, flow_id: str, edges: list[dict[str, str]]) -> dict[str, Any]:
        for edge in edges:
            self._node(flow_id, edge["target_node_id"])["images"].remove(edge["source_node_id"])
        return {"success": True}

    def _creative_delete_flow_nodes(self, flow_id: str, node_ids: list[str]) -> dict[str, Any]:
        flow = self._flow(flow_id)
        for node_id in node_ids:
            del flow[node_id]
        for node in flow.values():
            if "images" in node:
                node["images"] = [each for each in node["images"] if each not in node_ids]
        return {"success": True}

    def _creative_run_flow_nodes(self, flow_id: str, node_ids: list[str], generations_count: int) -> dict[str, Any]:
        [node_id] = node_ids
        node = self._node(flow_id, node_id)
        flow = self._flow(flow_id)
        images = [self.uploads[flow[each]["asset"]] for each in node["images"]]
        self.runs.append({**{key: node[key] for key in ("model", "prompt", "parameters")}, "images": images})
        image = self._new("IMAGE")
        started = {"success": True, "session_id": image.replace("IMAGE", "SESSION"), "credit_costs": {image: 30}}
        return {"flow_id": flow_id, "results": [started], "poll_after_seconds": 0}

    def _creative_get_flow_run_status(self, flow_id: str, session_ids: list[str]) -> dict[str, Any]:
        [session] = session_ids
        image = session.replace("SESSION", "IMAGE")
        self._checks[session] = self._checks.get(session, 0) + 1
        status = self.status if self._checks[session] >= self.checks_to_make else "generating"
        generation = {"id": image, "status": status, "price": {"credits": CREDITS, "price_cents": 0.61}}
        answer: dict[str, Any] = {"generations": [generation], "failures": [], "poll_after_seconds": 0}
        if status == "completed":
            link = f"https://elevenlabsusercontent.com/{image.removeprefix('IMAGE')}"
            answer["generation_links"] = [{"generation_id": image, "download_url": link}]
        if status == "failed":
            answer["failures"] = [{"generation_id": image, "error": "The prompt was refused."}]
        return answer
