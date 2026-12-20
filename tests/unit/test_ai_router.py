"""Tests for the webapp chat router (Ollama-backed)."""

import json
from types import SimpleNamespace

import httpx
import pytest

from windows_operations_mcp import ai
from windows_operations_mcp.ai import AIRouter


class _FakeMCP:
    async def list_tools(self):
        return [SimpleNamespace(name="winops_process_list"), SimpleNamespace(name="winops_svc_list")]


def _use_transport(monkeypatch, handler):
    """Route the router's httpx client through a MockTransport."""
    real_client = httpx.AsyncClient

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(ai.httpx, "AsyncClient", factory)


@pytest.fixture
def router(monkeypatch):
    monkeypatch.delenv("AI_MODEL", raising=False)
    return AIRouter(_FakeMCP())  # type: ignore[arg-type]


async def test_chat_sends_history_persona_and_tools(router, monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "nomic-embed-text:latest"}, {"name": "qwen3:8b"}]})
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200, json={"message": {"role": "assistant", "content": "<think>x</think>\nUse winops_svc_list."}}
        )

    _use_transport(monkeypatch, handler)
    history = [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "hello"},
        {"role": "system", "content": "drop me"},
    ]
    result = await router.process_command("list services", history, persona="Be brief.")

    assert result == {"status": "success", "response": "Use winops_svc_list.", "model": "qwen3:8b"}
    body = seen["body"]
    assert body["model"] == "qwen3:8b"
    assert body["stream"] is False
    system = body["messages"][0]
    assert system["role"] == "system"
    assert system["content"].startswith("Be brief.")
    assert "winops_process_list" in system["content"]
    assert [m["role"] for m in body["messages"][1:]] == ["user", "assistant", "user"]
    assert body["messages"][-1]["content"] == "list services"


async def test_chat_uses_configured_model_without_listing(monkeypatch):
    monkeypatch.setenv("AI_MODEL", "llama3.1:8b")
    paths = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return httpx.Response(200, json={"message": {"content": "ok"}})

    _use_transport(monkeypatch, handler)
    result = await AIRouter(_FakeMCP()).process_command("q")  # type: ignore[arg-type]
    assert result["model"] == "llama3.1:8b"
    assert paths == ["/api/chat"]


@pytest.mark.parametrize(
    ("installed", "expected"),
    [
        (["goedel8:latest", "llama3.1:8b"], "llama3.1:8b"),
        (["kimi-k2.6:cloud", "nomic-embed-text:latest", "gemma4:e4b"], "gemma4:e4b"),
    ],
)
async def test_model_default_and_fallback(router, monkeypatch, installed, expected):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": n} for n in installed]})
        return httpx.Response(200, json={"message": {"content": "ok"}})

    _use_transport(monkeypatch, handler)
    assert (await router.process_command("q"))["model"] == expected


async def test_chat_reports_ollama_down(router, monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    _use_transport(monkeypatch, handler)
    result = await router.process_command("q")
    assert result["status"] == "error"
    assert "not reachable" in result["response"]


async def test_chat_reports_ollama_error(router, monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3:8b"}]})
        return httpx.Response(404, json={"error": "model 'qwen3:8b' not found"})

    _use_transport(monkeypatch, handler)
    result = await router.process_command("q")
    assert result == {"status": "error", "response": "Ollama error (qwen3:8b): model 'qwen3:8b' not found"}


async def test_chat_reports_no_models(router, monkeypatch):
    _use_transport(monkeypatch, lambda request: httpx.Response(200, json={"models": []}))
    result = await router.process_command("q")
    assert result["status"] == "error"
    assert "no chat model" in result["response"]
