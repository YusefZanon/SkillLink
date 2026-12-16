"""Step 9: admin role, user suspension and knowledge-base management."""
import pytest
from sqlalchemy import text
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.main import app
from app.services import llm
from tests.conftest import register


async def make_admin(client, db_engine) -> dict:
    admin = await register(client, "client", name="Site Admin")
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE users SET role='admin' WHERE id=:id"), {"id": admin["user"]["id"]})
    return admin


@pytest.fixture
def fake_embeddings(monkeypatch):
    """Deterministic vectors so KB indexing does not need Ollama."""
    calls = []

    async def embed(texts):
        calls.append(list(texts))
        return [[(i % 7 + 1) / 10] * settings.embed_dim for i, _ in enumerate(texts)]

    monkeypatch.setattr(llm, "embed", embed)
    return calls


ADMIN_ENDPOINTS = [
    ("GET", "/api/admin/stats"),
    ("GET", "/api/admin/users"),
    ("GET", "/api/admin/kb/documents"),
    ("POST", "/api/admin/kb/reindex"),
]


@pytest.mark.parametrize("role", ["freelancer", "client"])
async def test_non_admins_are_forbidden(client, role):
    user = await register(client, role)
    for method, url in ADMIN_ENDPOINTS:
        response = await client.request(method, url, headers=user["headers"])
        assert response.status_code == 403, (method, url, response.text)


async def test_anonymous_is_unauthorized(client):
    client.cookies.clear()
    for method, url in ADMIN_ENDPOINTS:
        assert (await client.request(method, url)).status_code == 401


async def test_stats_and_user_search(client, db_engine):
    admin = await make_admin(client, db_engine)
    await register(client, "freelancer", name="Nour Hassan", email="nour@example.com")
    await register(client, "client", name="Omar Khaled", email="omar@example.com")

    stats = (await client.get("/api/admin/stats", headers=admin["headers"])).json()
    assert stats["users"] == {"admin": 1, "freelancer": 1, "client": 1}
    assert stats["suspendedUsers"] == 0

    found = (await client.get("/api/admin/users", headers=admin["headers"], params={"q": "nour"})).json()
    assert found["total"] == 1 and found["items"][0]["email"] == "nour@example.com"
    clients = (await client.get("/api/admin/users", headers=admin["headers"], params={"role": "client"})).json()
    assert [u["fullName"] for u in clients["items"]] == ["Omar Khaled"]


async def test_admin_cannot_suspend_self(client, db_engine):
    admin = await make_admin(client, db_engine)
    response = await client.patch(f"/api/admin/users/{admin['user']['id']}", headers=admin["headers"],
                                  json={"isActive": False})
    assert response.status_code == 400


async def test_suspension_ends_sessions_and_reactivation_restores_login(client, db_engine):
    admin = await make_admin(client, db_engine)
    client.cookies.clear()
    target = await register(client, "freelancer", email="target@example.com")
    assert client.cookies.get("sl_refresh"), "registration should set the refresh cookie"

    suspended = await client.patch(f"/api/admin/users/{target['user']['id']}", headers=admin["headers"],
                                   json={"isActive": False})
    assert suspended.status_code == 200 and suspended.json()["isActive"] is False

    # Access token, refresh token and login all stop working.
    assert (await client.get("/api/auth/me", headers=target["headers"])).status_code == 401
    assert (await client.post("/api/auth/refresh")).status_code == 401
    login = await client.post("/api/auth/login", json={"email": "target@example.com", "password": target["password"]})
    assert login.status_code == 403

    stats = (await client.get("/api/admin/stats", headers=admin["headers"])).json()
    assert stats["suspendedUsers"] == 1

    await client.patch(f"/api/admin/users/{target['user']['id']}", headers=admin["headers"], json={"isActive": True})
    login = await client.post("/api/auth/login", json={"email": "target@example.com", "password": target["password"]})
    assert login.status_code == 200


async def test_suspension_closes_open_websocket(client, db_engine):
    admin = await make_admin(client, db_engine)
    target = await register(client, "freelancer")
    with TestClient(app) as sync_client:
        with sync_client.websocket_connect(f"/ws?token={target['token']}") as ws:
            assert ws.receive_json()["type"] == "ready"
            response = sync_client.patch(f"/api/admin/users/{target['user']['id']}", headers=admin["headers"],
                                         json={"isActive": False})
            assert response.status_code == 200
            with pytest.raises(WebSocketDisconnect) as exc:
                for _ in range(5):
                    ws.receive_json()
            assert exc.value.code == 4401


async def test_admin_is_refused_on_websocket(client, db_engine):
    admin = await make_admin(client, db_engine)
    with TestClient(app) as sync_client:
        with sync_client.websocket_connect(f"/ws?token={admin['token']}") as ws:
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
            assert exc.value.code == 4401


GUIDE = """---
slug: payments-faq
language: en
title: Payments FAQ
---

# Payments FAQ

## How are freelancers paid?

SkillLink does not process payments between clients and freelancers. Agree on the payment terms directly.

## Are token purchases real?

No. Token purchases in the Token Store are a demo and no real money is charged.
"""


async def test_kb_create_update_reindex_delete(client, db_engine, fake_embeddings):
    admin = await make_admin(client, db_engine)
    created = await client.post("/api/admin/kb/documents", headers=admin["headers"], json={"markdown": GUIDE})
    assert created.status_code == 201, created.text
    doc = created.json()
    assert doc["slug"] == "payments-faq" and doc["language"] == "en" and doc["source"] == "admin"
    assert doc["indexed"] is True and doc["chunks"] >= 1

    duplicate = await client.post("/api/admin/kb/documents", headers=admin["headers"], json={"markdown": GUIDE})
    assert duplicate.status_code == 409

    calls_before = len(fake_embeddings)
    updated = await client.put(f"/api/admin/kb/documents/{doc['id']}", headers=admin["headers"], json={
        "title": "Payments and Tokens FAQ",
        "content": "## Refunds\n\nTokens are refunded when you withdraw an application that is still under review.",
    })
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["title"] == "Payments and Tokens FAQ" and body["indexed"] is True
    assert len(fake_embeddings) > calls_before, "updating the content must re-index the document"

    async with db_engine.connect() as conn:
        chunks = (await conn.execute(text(
            "SELECT content FROM kb_chunks WHERE document_id=:id ORDER BY chunk_index"), {"id": doc["id"]})).scalars().all()
    assert len(chunks) == body["chunks"]
    assert any("refunded" in c for c in chunks) and not any("does not process payments" in c for c in chunks)

    # Saving the same content again does not re-embed.
    calls_before = len(fake_embeddings)
    same = await client.put(f"/api/admin/kb/documents/{doc['id']}", headers=admin["headers"], json={
        "title": "Payments and Tokens FAQ",
        "content": "## Refunds\n\nTokens are refunded when you withdraw an application that is still under review.",
    })
    assert same.status_code == 200 and len(fake_embeddings) == calls_before

    cannot_move = await client.put(f"/api/admin/kb/documents/{doc['id']}", headers=admin["headers"],
                                   json={"markdown": GUIDE.replace("payments-faq", "other-slug")})
    assert cannot_move.status_code == 422

    forced = await client.post("/api/admin/kb/reindex", headers=admin["headers"], params={"force": "true"})
    assert forced.status_code == 200 and forced.json()["documentsIndexed"] >= 1

    deleted = await client.delete(f"/api/admin/kb/documents/{doc['id']}", headers=admin["headers"])
    assert deleted.status_code == 204
    assert (await client.get("/api/admin/kb/documents", headers=admin["headers"])).json() == []


async def test_kb_rejects_bad_documents(client, db_engine, fake_embeddings):
    admin = await make_admin(client, db_engine)
    no_slug = await client.post("/api/admin/kb/documents", headers=admin["headers"],
                                json={"markdown": "# Title only\n\nSome text"})
    assert no_slug.status_code == 422
    bad_language = await client.post("/api/admin/kb/documents", headers=admin["headers"], json={
        "slug": "hello-world", "language": "fr", "title": "Hello", "content": "Bonjour"})
    assert bad_language.status_code == 422


async def test_built_in_guide_pages_cannot_be_deleted(client, db_engine, fake_embeddings, monkeypatch):
    import os
    kb_dir = os.environ.get("KB_SOURCE_DIR", "/app/kb")
    if not os.path.isdir(kb_dir):
        pytest.skip("guide files are not mounted")
    monkeypatch.setattr(settings, "kb_dir", kb_dir)
    admin = await make_admin(client, db_engine)
    created = await client.post("/api/admin/kb/documents", headers=admin["headers"], json={
        "slug": "getting-started", "language": "en", "title": "Getting Started", "content": "## Intro\n\nWelcome."})
    assert created.status_code == 201, created.text
    refused = await client.delete(f"/api/admin/kb/documents/{created.json()['id']}", headers=admin["headers"])
    assert refused.status_code == 400
