"""Step 5: conversations, messages and the WebSocket."""
from datetime import datetime

import pytest
from sqlalchemy import text
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app
from tests.conftest import create_job, register


async def _setup(client):
    owner = await register(client, "client", name="Client One")
    freelancer = await register(client, "freelancer", name="Free Lancer")
    stranger = await register(client, "freelancer", name="Stranger")
    job = await create_job(client, owner["headers"])
    application = (await client.post(f"/api/jobs/{job['id']}/apply", headers=freelancer["headers"])).json()
    return owner, freelancer, stranger, job, application


async def test_only_participants_can_open_and_read(client):
    owner, freelancer, stranger, _, application = await _setup(client)
    forbidden = await client.post("/api/conversations", headers=stranger["headers"],
                                  json={"applicationId": application["id"]})
    assert forbidden.status_code == 403

    created = await client.post("/api/conversations", headers=owner["headers"],
                                json={"applicationId": application["id"]})
    assert created.status_code == 200, created.text
    conversation = created.json()
    assert conversation["otherUser"]["fullName"] == "Free Lancer"
    again = await client.post("/api/conversations", headers=freelancer["headers"],
                              json={"applicationId": application["id"]})
    assert again.json()["id"] == conversation["id"]
    assert again.json()["otherUser"]["fullName"] == "Client One"

    cid = conversation["id"]
    assert (await client.get(f"/api/conversations/{cid}/messages", headers=stranger["headers"])).status_code == 403
    send = await client.post(f"/api/conversations/{cid}/messages", headers=stranger["headers"], json={"body": "hi"})
    assert send.status_code == 403
    admin_like = await client.get("/api/conversations", headers=stranger["headers"])
    assert admin_like.json() == []


async def test_paging_and_unread_counts(client):
    owner, freelancer, _, _, application = await _setup(client)
    cid = (await client.post("/api/conversations", headers=owner["headers"],
                             json={"applicationId": application["id"]})).json()["id"]
    for i in range(7):
        response = await client.post(f"/api/conversations/{cid}/messages", headers=owner["headers"],
                                     json={"body": f"message {i}"})
        assert response.status_code == 201

    empty = await client.post(f"/api/conversations/{cid}/messages", headers=owner["headers"], json={"body": "   "})
    assert empty.status_code == 422

    latest = (await client.get(f"/api/conversations/{cid}/messages", headers=freelancer["headers"],
                               params={"limit": 3})).json()
    assert [m["body"] for m in latest] == ["message 4", "message 5", "message 6"]
    older = (await client.get(f"/api/conversations/{cid}/messages", headers=freelancer["headers"],
                              params={"limit": 3, "before": latest[0]["createdAt"]})).json()
    assert [m["body"] for m in older] == ["message 1", "message 2", "message 3"]

    listing = (await client.get("/api/conversations", headers=freelancer["headers"])).json()
    assert listing[0]["unreadCount"] == 7
    assert listing[0]["lastMessage"]["body"] == "message 6"
    assert (await client.get("/api/conversations/unread-count", headers=freelancer["headers"])).json()["unread"] == 7
    owner_view = (await client.get("/api/conversations", headers=owner["headers"])).json()
    assert owner_view[0]["unreadCount"] == 0

    read = await client.post(f"/api/conversations/{cid}/read", headers=freelancer["headers"])
    assert read.status_code == 200
    listing = (await client.get("/api/conversations", headers=freelancer["headers"])).json()
    assert listing[0]["unreadCount"] == 0
    owner_view = (await client.get("/api/conversations", headers=owner["headers"])).json()
    assert datetime.fromisoformat(owner_view[0]["otherLastReadAt"]) >= datetime.fromisoformat(latest[-1]["createdAt"])


async def test_suspended_user_cannot_send(client, db_engine):
    owner, freelancer, _, _, application = await _setup(client)
    cid = (await client.post("/api/conversations", headers=owner["headers"],
                             json={"applicationId": application["id"]})).json()["id"]
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE users SET is_active=false WHERE id=:id"), {"id": freelancer["user"]["id"]})
    response = await client.post(f"/api/conversations/{cid}/messages", headers=freelancer["headers"],
                                 json={"body": "still here?"})
    assert response.status_code == 401


def _receive_until(ws, event_type: str, limit: int = 10) -> dict:
    for _ in range(limit):
        event = ws.receive_json()
        if event["type"] == event_type:
            return event
    raise AssertionError(f"Did not receive {event_type}")


async def test_websocket_live_delivery(client):
    owner, freelancer, _, _, application = await _setup(client)
    cid = (await client.post("/api/conversations", headers=owner["headers"],
                             json={"applicationId": application["id"]})).json()["id"]

    with TestClient(app) as sync_client:
        with sync_client.websocket_connect(f"/ws?token={freelancer['token']}") as ws_freelancer:
            assert ws_freelancer.receive_json()["type"] == "ready"
            with sync_client.websocket_connect(f"/ws?token={owner['token']}") as ws_owner:
                assert ws_owner.receive_json()["type"] == "ready"
                presence = _receive_until(ws_freelancer, "presence")
                assert presence["online"] is True and presence["userId"] == owner["user"]["id"]

                # Typing indicator goes to the other participant only.
                ws_owner.send_json({"type": "typing", "conversationId": cid, "isTyping": True})
                typing = _receive_until(ws_freelancer, "typing")
                assert typing["conversationId"] == cid

                response = sync_client.post(f"/api/conversations/{cid}/messages", headers=owner["headers"],
                                            json={"body": "Hello over websocket"})
                assert response.status_code == 201
                event = _receive_until(ws_freelancer, "message.new")
                assert event["message"]["body"] == "Hello over websocket"
                # The sender's own socket also gets it (keeps other tabs in sync).
                assert _receive_until(ws_owner, "message.new")["message"]["id"] == event["message"]["id"]

                ws_freelancer.send_json({"type": "read", "conversationId": cid})
                read = _receive_until(ws_owner, "message.read")
                assert read["userId"] == freelancer["user"]["id"]

            offline = _receive_until(ws_freelancer, "presence")
            assert offline["online"] is False

        stored = sync_client.get(f"/api/conversations/{cid}/messages", headers=freelancer["headers"]).json()
        assert stored[-1]["body"] == "Hello over websocket"


def test_websocket_rejects_bad_token():
    with TestClient(app) as sync_client:
        for url in ("/ws", "/ws?token=not-a-token"):
            with sync_client.websocket_connect(url) as ws:
                with pytest.raises(WebSocketDisconnect) as exc:
                    ws.receive_json()
                assert exc.value.code == 4401
