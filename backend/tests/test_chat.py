import json
from uuid import uuid4

import httpx2
import pytest
from openai import OpenAI

from app.chat import provider

ROOT = "/api/chat/conversations"
STREAM = "/api/chat/stream"


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "demo")
    monkeypatch.setattr(provider, "sleep", lambda _: None)


def send(client, **data):
    response = client.post(STREAM, json=data)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    return [json.loads(line) for line in response.text.splitlines()]


def test_chat_history_and_revision(client):
    chunks = send(client, message="如何查看假期余额？")
    assert len(chunks) > 2
    summary = chunks[-1]["done"]
    assert summary["revision"] == 1
    path = ROOT + "/" + summary["id"]
    assert client.get(path).json()[0]["answer"] == "".join(e["delta"] for e in chunks[:-1])
    followup = dict(conversation_id=summary["id"], revision=1, message="draft an email")
    assert send(client, **followup)[-1]["done"]["revision"] == 2
    assert client.post(STREAM, json=followup).status_code == 409
    assert len(client.get(path).json()) == 2
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get(ROOT).json()["conversations"] == []


def test_private_chat(client, account):
    key = send(client, message="hello")[-1]["done"]["id"]
    client.post("/api/auth/login", json=account())
    assert client.get(ROOT).json()["conversations"] == []
    assert client.get(ROOT + "/" + key).status_code == 404
    assert client.delete(ROOT + "/" + key).status_code == 404
    assert client.post(STREAM, json=dict(message="x", conversation_id=key)).status_code == 404
    client.cookies.clear()
    assert client.get(ROOT).status_code == 401
    assert client.post(STREAM, json={"message": "x"}).status_code == 401


def test_guardrails(client, monkeypatch):
    for message in ("  ", "x" * 2001, "a\x00b"):
        assert client.post(STREAM, json={"message": message}).status_code == 422
    assert client.post(STREAM, json=dict(message="x", role="system")).status_code == 422
    assert client.post(STREAM, headers={"X-HR-Request": "0"}, json={"message":"x"}).status_code == 403
    send(client, message="offline only")
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert client.get(ROOT).json()["conversations"] == []
    assert client.post(STREAM, json={"message":"x"}).status_code == 409
    assert client.post(STREAM, json={"message":"x", "provider":"openai"}).status_code == 503


def test_interrupted_stream(client, monkeypatch):
    def broken(*args):
        yield "partial"
        raise RuntimeError("private provider error")

    monkeypatch.setattr(provider, "generate", broken)
    events = send(client, message="test")
    assert "error" in events[-1] and "private" not in str(events)
    assert not client.get(ROOT).json()["conversations"]


def test_openai_sdk_with_mock_transport(client, monkeypatch):
    calls = []

    def handle(request):
        assert request.url.path == "/v1/responses"
        calls.append(json.loads(request.content))
        events = [{"type": "response.output_text.delta", "delta": "Hello"},
                  {"type": "response.output_text.delta", "delta": " world"},
                  {"type": "response.completed", "response": {"status": "completed"}}]
        if calls[-1]["input"][-1]["content"] == "My balance":
            events = [{"type": "response.output_item.done", "output_index": 0, "item": {
                "type": "function_call", "name": "get_leave_balance", "call_id": "call_1",
                "arguments": '{"year":2027}', "status": "completed", "id": "fc_1"
            }}, events[-1]]
        stream = "".join("data: " + json.dumps(item) + "\n\n" for item in events)
        return httpx2.Response(200, headers={"Content-Type": "text/event-stream"}, text=stream)

    def sdk(**kwargs):
        return OpenAI(**kwargs, http_client=httpx2.Client(transport=httpx2.MockTransport(handle)))

    monkeypatch.setattr(provider, "OpenAI", sdk)
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", uuid4().hex)
    first = send(client, provider="openai", message="First")
    assert first[0] == {"delta": "Hello"}, first
    key = first[-1]["done"]["id"]
    send(client, provider="openai", message="Next", conversation_id=key, revision=1)
    assert calls[-1]["store"] is False and calls[-1]["stream"] is True
    assert calls[-1]["input"] == [
        {"role":"user","content":"First"}, {"role":"assistant","content":"Hello world"},
        {"role":"user","content":"Next"},
    ]
    result = send(client, provider="openai", message="My balance")[-1]
    assert result["tool"]["name"] == "get_leave_balance"
    assert calls[-1]["parallel_tool_calls"] is False
    assert {t["name"] for t in calls[-1]["tools"]} == {
        "get_my_profile", "get_leave_balance", "check_leave_eligibility", "prepare_leave"
    }
    assert all(t["strict"] for t in calls[-1]["tools"])
    send(client, provider="openai", message="Next", conversation_id=result["done"]["id"], revision=1)
    assert calls[-1]["input"] == [{"role": "user", "content": "Next"}]
    source = {"filename": "Test.pdf", "page": 2, "number": 4, "text": "Example evidence"}
    monkeypatch.setattr("app.chat.routes.lookup", lambda db, message: [source])
    result = send(client, provider="openai", message="Policy?")
    assert result[-1]["sources"] == [source]
    assert json.loads(calls[-1]["input"][-1]["content"]) == {
        "question": "Policy?", "excerpts": [{"number": 1, "text": "Example evidence"}]
    }
