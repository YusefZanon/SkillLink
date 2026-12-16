"""End-to-end smoke test of the running stack, through nginx like a browser.

Run inside the compose network after `docker compose up -d`:
    docker compose run --rm --no-deps -v "${PWD}/backend:/app" backend python -m tests.smoke_stack

Uses the demo accounts (SEED_DEMO_DATA=true). It applies to a job and withdraws again, so the
demo freelancer ends up with one extra "withdrawn" application.
"""
import asyncio
import json
import os
import sys
import time

import httpx
import websockets

BASE = os.environ.get("SMOKE_BASE_URL", "http://frontend")
WS_BASE = BASE.replace("http", "ws", 1)
DEMO_PASSWORD = "Demo12345"
FREELANCERS = ["mohamed.ahmed", "mariam.ali", "youssef.ibrahim", "nour.hassan"]

results: list[tuple[bool, str]] = []


def check(ok: bool, label: str) -> bool:
    results.append((ok, label))
    print(("PASS " if ok else "FAIL ") + label)
    return ok


async def login(email: str) -> tuple[httpx.AsyncClient, dict]:
    client = httpx.AsyncClient(base_url=BASE, timeout=120)
    response = await client.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})
    response.raise_for_status()
    body = response.json()
    client.headers["Authorization"] = f"Bearer {body['accessToken']}"
    return client, body


async def ask(client: httpx.AsyncClient, question: str) -> dict:
    started = time.perf_counter()
    first = None
    answer, sources, meta = [], [], {}
    async with client.stream("POST", "/api/assistant/chat", json={"message": question}) as response:
        response.raise_for_status()
        buffer = ""
        async for text in response.aiter_text():
            buffer += text
            while "\n\n" in buffer:
                block, buffer = buffer.split("\n\n", 1)
                event = next((line[6:].strip() for line in block.splitlines() if line.startswith("event:")), "")
                data = json.loads(next(line[5:].strip() for line in block.splitlines() if line.startswith("data:")))
                if event == "meta":
                    meta = data
                elif event == "token":
                    if first is None:
                        first = time.perf_counter() - started
                    answer.append(data["t"])
                elif event == "sources":
                    sources = data
    return {"first": first, "total": time.perf_counter() - started, "answer": "".join(answer),
            "sources": sources, "language": meta.get("language")}


async def main() -> int:
    async with httpx.AsyncClient(base_url=BASE, timeout=30) as anon:
        health = (await anon.get("/api/health")).json()
        check(health.get("db") == "ok" and health.get("ollama") == "ok", f"health: db/ollama ok ({health})")
        check(all(health.get("models", {}).values()) and len(health.get("models", {})) == 2, "both models installed")
        check(health.get("kb", {}).get("documents") == 24 and health["kb"]["indexed"] == 24, "24 guide pages indexed")

        page = await anon.get("/jobs")
        check(page.status_code == 200 and "<div id=\"root\">" in page.text, "SPA route /jobs serves index.html")
        check(page.headers.get("x-frame-options") == "DENY" and page.headers.get("x-content-type-options") == "nosniff",
              "security headers on pages")
        check((await anon.get("/api/auth/me")).status_code == 401, "anonymous /api/auth/me is 401")
        check((await anon.post("/api/assistant/chat", json={"message": "hi"})).status_code == 401,
              "anonymous assistant is 401")

    # Find a demo freelancer with a conversation.
    freelancer = conversations = None
    for name in FREELANCERS:
        client, _ = await login(f"{name}@demo.skilllink.app")
        found = (await client.get("/api/conversations")).json()
        if found:
            freelancer, conversations = client, found
            break
        await client.aclose()
    if not check(freelancer is not None, "a demo freelancer has a conversation"):
        return 1

    # Refresh cookie through nginx.
    refreshed = await freelancer.post("/api/auth/refresh")
    check(refreshed.status_code == 200 and refreshed.json()["accessToken"], "refresh cookie works through nginx")
    freelancer.headers["Authorization"] = f"Bearer {refreshed.json()['accessToken']}"

    # Apply and withdraw.
    me = (await freelancer.get("/api/auth/me")).json()
    jobs = (await freelancer.get("/api/jobs", params={"pageSize": 50})).json()["items"]
    target = next((j for j in jobs if not j["myApplicationStatus"] and j["tokensRequired"] <= me["tokenBalance"]), None)
    if check(target is not None, "found an open job to apply to"):
        applied = await freelancer.post(f"/api/jobs/{target['id']}/apply", json={"coverLetter": "Smoke test"})
        check(applied.status_code == 201, f"apply -> {applied.status_code}")
        after = (await freelancer.get("/api/auth/me")).json()["tokenBalance"]
        check(after == me["tokenBalance"] - target["tokensRequired"], f"balance dropped by {target['tokensRequired']}")
        withdrawn = await freelancer.post(f"/api/applications/{applied.json()['id']}/withdraw")
        check(withdrawn.status_code == 200, "withdraw")
        refunded = (await freelancer.get("/api/auth/me")).json()["tokenBalance"]
        check(refunded == me["tokenBalance"], "tokens refunded")

    # Live messaging through the nginx WebSocket proxy.
    conversation = conversations[0]
    client_email = conversation["otherUser"]["fullName"].lower().replace(" ", ".") + "@demo.skilllink.app"
    client_http, client_body = await login(client_email)
    freelancer_token = freelancer.headers["Authorization"].split()[1]
    async with websockets.connect(f"{WS_BASE}/ws?token={freelancer_token}") as ws:
        ready = json.loads(await asyncio.wait_for(ws.recv(), 10))
        check(ready["type"] == "ready", "WebSocket ready through nginx")
        text = f"Smoke test message {int(time.time())}"
        sent = await client_http.post(f"/api/conversations/{conversation['id']}/messages", json={"body": text})
        check(sent.status_code == 201, "client sends a message")
        received = None
        deadline = time.time() + 10
        while time.time() < deadline:
            event = json.loads(await asyncio.wait_for(ws.recv(), 10))
            if event["type"] == "message.new":
                received = event
                break
        check(received is not None and received["message"]["body"] == text, "freelancer receives it live")

    # Assistant through nginx (SSE must not be buffered).
    for question in ("How many tokens does it cost to apply to a job?", "كيف أسحب طلبي وهل أسترد التوكنز؟"):
        result = await ask(freelancer, question)
        ok = result["first"] is not None and result["answer"] and result["sources"]
        check(bool(ok), f"assistant [{result['language']}] first token {result['first'] and round(result['first'], 2)}s, "
                        f"total {result['total']:.1f}s, {len(result['sources'])} sources")
        print("   ", result["answer"][:300].replace("\n", " "))
    refusal = await ask(freelancer, "Write me a poem about the sea")
    check(refusal["first"] is not None and not refusal["sources"] and "SkillLink" in refusal["answer"],
          "off-topic question refused")

    await freelancer.aclose()
    await client_http.aclose()
    failed = [label for ok, label in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
