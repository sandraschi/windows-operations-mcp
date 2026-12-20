import os
import re
from typing import Any

import httpx
from fastmcp import FastMCP

# Ollama base URL and model. AI_MODEL unset -> DEFAULT_MODEL if installed, else the first
# installed local chat model.
DEFAULT_MODEL = "llama3.1:8b"
OLLAMA_URL = os.getenv("AI_ENDPOINT", "http://127.0.0.1:11434").rstrip("/")
CHAT_TIMEOUT_S = float(os.getenv("AI_TIMEOUT", "120"))
MAX_HISTORY = 20

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)

SYSTEM_PROMPT = (
    "You are the assistant in the Windows Operations MCP webapp on a Windows PC. "
    "Answer questions about Windows administration concisely and accurately. "
    "You cannot run commands yourself. When one of the server's MCP tools would do the job, "
    "name the tool and the operation to use. Available tools: {tools}."
)


class AIRouter:
    """Webapp chat backed by a local Ollama model."""

    def __init__(self, mcp_app: FastMCP):
        self.mcp = mcp_app
        self.base_url = OLLAMA_URL
        self.model = os.getenv("AI_MODEL", "")

    async def _resolve_model(self, client: httpx.AsyncClient) -> str:
        if self.model:
            return self.model
        resp = await client.get(f"{self.base_url}/api/tags")
        resp.raise_for_status()
        names = [
            m["name"]
            for m in resp.json().get("models", [])
            if "embed" not in m["name"]
            and "embedding" not in (m.get("capabilities") or [])
            and not m["name"].endswith(":cloud")  # cloud models need an ollama.com sign-in
        ]
        if names:
            self.model = DEFAULT_MODEL if DEFAULT_MODEL in names else names[0]
            return self.model
        raise RuntimeError("Ollama has no chat model installed. Pull one, e.g. `ollama pull qwen3:8b`.")

    async def process_command(
        self,
        query: str,
        history: list[dict[str, str]] | None = None,
        persona: str | None = None,
    ) -> dict[str, Any]:
        """Answer a chat message with the local Ollama model.

        Args:
            query: The user's new message.
            history: Earlier turns as ``{"role", "content"}`` dicts; the last 20 are sent.
            persona: Optional extra system instruction (the webapp's personality picker).

        Returns a dict with ``status`` ("success" or "error"), ``response`` (text to show) and,
        on success, ``model``. Errors are reported in ``response`` so the chat can display them.
        """
        tools = ", ".join(await self.get_tools_list())
        system = SYSTEM_PROMPT.format(tools=tools)
        if persona:
            system = f"{persona}\n\n{system}"
        messages: list[dict[str, str]] = [{"role": "system", "content": system}]
        for turn in (history or [])[-MAX_HISTORY:]:
            if turn.get("role") in ("user", "assistant") and turn.get("content"):
                messages.append({"role": turn["role"], "content": turn["content"]})
        messages.append({"role": "user", "content": query})

        try:
            async with httpx.AsyncClient(timeout=CHAT_TIMEOUT_S) as client:
                model = await self._resolve_model(client)
                resp = await client.post(
                    f"{self.base_url}/api/chat",
                    json={"model": model, "messages": messages, "stream": False},
                )
                if resp.status_code != 200:
                    detail = resp.json().get("error", resp.text) if resp.content else resp.reason_phrase
                    return {"status": "error", "response": f"Ollama error ({model}): {detail}"}
                content = resp.json().get("message", {}).get("content", "")
        except httpx.ConnectError:
            return {
                "status": "error",
                "response": f"Ollama is not reachable at {self.base_url}. Start it with `ollama serve`.",
            }
        except httpx.TimeoutException:
            return {"status": "error", "response": f"Ollama did not answer within {CHAT_TIMEOUT_S:.0f}s."}
        except (httpx.HTTPError, RuntimeError) as e:
            return {"status": "error", "response": str(e)}

        answer = _THINK_RE.sub("", content).strip()
        return {"status": "success", "response": answer or "(the model returned an empty answer)", "model": model}

    async def get_tools_list(self) -> list[str]:
        """Get list of registered MCP tools."""
        tools = await self.mcp.list_tools()
        return [t.name for t in tools]

    async def get_workflows_list(self) -> list[dict[str, Any]]:
        """Get list of predefined Windows workflows."""
        return [
            {
                "id": "service_audit",
                "name": "Service Health Audit",
                "description": "Check status of all critical Windows services",
            },
            {
                "id": "disk_cleanup",
                "name": "System Disk Cleanup",
                "description": "Identify and remove temporary system files",
            },
            {
                "id": "process_monitor",
                "name": "Critical Process Monitor",
                "description": "Monitor and restart critical system processes",
            },
            {
                "id": "backup_verify",
                "name": "Backup Verification",
                "description": "Verify integrity of latest system backups",
            },
        ]
