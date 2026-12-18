"""Step 7: assistant endpoint behaviour that does not need a running model."""
import json

import pytest
from sqlalchemy import text

from app.core.config import settings
from app.services import llm, rag
from tests.conftest import register


def parse_sse(body: str) -> list[tuple[str, object]]:
    events = []
    for block in body.strip().split("\n\n"):
        name, data = "message", None
        for line in block.splitlines():
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data = json.loads(line[5:].strip())
        events.append((name, data))
    return events


def answer_of(events) -> str:
    return "".join(data["t"] for name, data in events if name == "token")


async def test_requires_login(client):
    client.cookies.clear()
    response = await client.post("/api/assistant/chat", json={"message": "How do tokens work?"})
    assert response.status_code == 401
    assert (await client.get("/api/assistant/sessions")).status_code == 401


async def test_greeting_is_answered_without_the_model(client, monkeypatch):
    async def fail(*_args, **_kwargs):
        raise AssertionError("the model must not be called for greetings")

    monkeypatch.setattr(llm, "embed", fail)
    user = await register(client)
    response = await client.post("/api/assistant/chat", headers=user["headers"], json={"message": "مرحبا"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    assert events[0][0] == "meta" and events[0][1]["language"] == "ar"
    assert answer_of(events) == rag.GREETING_REPLY["ar"]
    assert events[-1][0] == "done"


async def test_off_topic_question_is_refused_in_its_language(client, monkeypatch):
    async def nothing_relevant(*_args, **_kwargs):
        return []

    monkeypatch.setattr(rag, "retrieve", nothing_relevant)
    user = await register(client)
    english = parse_sse((await client.post("/api/assistant/chat", headers=user["headers"],
                                           json={"message": "Write me a poem about the sea"})).text)
    assert answer_of(english) == rag.REFUSAL_REPLY["en"]
    assert ("sources", []) in english
    arabic = parse_sse((await client.post("/api/assistant/chat", headers=user["headers"],
                                          json={"message": "ما هي عاصمة فرنسا؟"})).text)
    assert answer_of(arabic) == rag.REFUSAL_REPLY["ar"]


async def test_model_failure_returns_friendly_error(client, monkeypatch):
    async def broken(*_args, **_kwargs):
        raise llm.LLMError("connection refused")

    monkeypatch.setattr(llm, "embed", broken)
    user = await register(client)
    events = parse_sse((await client.post("/api/assistant/chat", headers=user["headers"],
                                          json={"message": "How do I apply to a job?"})).text)
    assert ("error", {"message": rag.ERROR_REPLY["en"]}) in events
    assert events[-1][0] == "done"


async def test_rate_limit(client):
    limit = settings.assistant_rate_limit_per_minute
    user = await register(client)
    statuses = []
    for _ in range(limit + 1):
        response = await client.post("/api/assistant/chat", headers=user["headers"], json={"message": "hi"})
        statuses.append(response.status_code)
    assert statuses == [200] * limit + [429]
    assert "too quickly" in response.json()["detail"]
    other = await register(client)
    assert (await client.post("/api/assistant/chat", headers=other["headers"], json={"message": "hi"})).status_code == 200


@pytest.mark.parametrize("message", ["", "   ", "x" * 1001])
async def test_question_validation(client, message):
    user = await register(client)
    response = await client.post("/api/assistant/chat", headers=user["headers"], json={"message": message})
    assert response.status_code == 422


async def test_sessions_are_private_and_deletable(client):
    owner = await register(client)
    other = await register(client, "client")
    first = parse_sse((await client.post("/api/assistant/chat", headers=owner["headers"],
                                         json={"message": "hello"})).text)
    session_id = first[0][1]["sessionId"]
    # A follow-up in the same session.
    follow = parse_sse((await client.post("/api/assistant/chat", headers=owner["headers"],
                                          json={"message": "thanks", "sessionId": session_id})).text)
    assert follow[0][1]["sessionId"] == session_id

    sessions = (await client.get("/api/assistant/sessions", headers=owner["headers"])).json()
    assert [s["id"] for s in sessions] == [session_id]
    messages = (await client.get(f"/api/assistant/sessions/{session_id}", headers=owner["headers"])).json()
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]

    assert (await client.get(f"/api/assistant/sessions/{session_id}", headers=other["headers"])).status_code == 404
    assert (await client.post("/api/assistant/chat", headers=other["headers"],
                              json={"message": "hi", "sessionId": session_id})).status_code == 404
    assert (await client.delete(f"/api/assistant/sessions/{session_id}", headers=other["headers"])).status_code == 404

    assert (await client.delete(f"/api/assistant/sessions/{session_id}", headers=owner["headers"])).status_code == 204
    assert (await client.get("/api/assistant/sessions", headers=owner["headers"])).json() == []


def fake_model(monkeypatch, *pieces: str, error: Exception | None = None):
    async def retrieve(*_args, **_kwargs):
        return [rag.RetrievedChunk(id="1", slug="messaging", language="en", document_title="Messaging",
                                   section_title="Messaging", content="Guide text", similarity=0.9)]

    async def chat_stream(_messages, **_kwargs):
        for piece in pieces:
            yield piece
        if error:
            raise error

    monkeypatch.setattr(rag, "retrieve", retrieve)
    monkeypatch.setattr(llm, "chat_stream", chat_stream)


async def _balance(client, user) -> int:
    return (await client.get("/api/auth/me", headers=user["headers"])).json()["tokenBalance"]


async def test_an_answer_costs_tokens(client, monkeypatch):
    fake_model(monkeypatch, "Open ", "Messages.")
    for role in ("freelancer", "client"):
        user = await register(client, role)
        events = parse_sse((await client.post("/api/assistant/chat", headers=user["headers"],
                                              json={"message": "How do messages work?"})).text)
        assert answer_of(events) == "Open Messages."
        assert events[-1][1]["tokensCharged"] == 5
        assert await _balance(client, user) == 35


@pytest.mark.parametrize("pieces", [(), ("Half an ans",)])
async def test_a_failed_answer_is_refunded(client, monkeypatch, pieces):
    fake_model(monkeypatch, *pieces, error=llm.LLMError("stopped"))
    user = await register(client)
    events = parse_sse((await client.post("/api/assistant/chat", headers=user["headers"],
                                          json={"message": "How do messages work?"})).text)
    assert events[-1][1]["tokensCharged"] == 0
    assert await _balance(client, user) == 40


async def test_greetings_and_refusals_are_free(client, monkeypatch):
    async def nothing_relevant(*_args, **_kwargs):
        return []

    monkeypatch.setattr(rag, "retrieve", nothing_relevant)
    user = await register(client)
    for message in ("hello", "Write me a poem about the sea"):
        await client.post("/api/assistant/chat", headers=user["headers"], json={"message": message})
    assert await _balance(client, user) == 40


async def test_no_answer_without_tokens(client, db_engine, monkeypatch):
    fake_model(monkeypatch, "Never sent")
    user = await register(client, email="empty@example.com")
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE users SET token_balance=4 WHERE email='empty@example.com'"))
    response = await client.post("/api/assistant/chat", headers=user["headers"], json={"message": "How do messages work?"})
    assert response.status_code == 402
    assert (await client.get("/api/assistant/sessions", headers=user["headers"])).json() == []
