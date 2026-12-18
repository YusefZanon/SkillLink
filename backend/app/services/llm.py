"""Thin async client for the Ollama HTTP API."""
import json
import logging
from collections.abc import AsyncIterator

import httpx

from app.core.config import settings

log = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


def _client(timeout: float = 120.0, connect: float = 10.0) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=settings.ollama_url, timeout=httpx.Timeout(timeout, connect=connect))


async def embed(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    async with _client() as client:
        response = await client.post("/api/embed", json={"model": settings.embed_model, "input": texts})
    if response.status_code != 200:
        raise LLMError(f"Embedding failed ({response.status_code}): {response.text[:300]}")
    embeddings = response.json().get("embeddings") or []
    if len(embeddings) != len(texts):
        raise LLMError("Embedding count mismatch.")
    return embeddings


CHAT_CONTEXT = 8192  # must match between warm-up and chat, or Ollama reloads the model


async def warm_up() -> None:
    """Loads the chat model into GPU memory so the first question does not wait for it."""
    async with _client(timeout=600.0) as client:
        response = await client.post("/api/chat", json={
            "model": settings.llm_model, "messages": [], "options": {"num_ctx": CHAT_CONTEXT},
        })
    if response.status_code != 200:
        raise LLMError(f"Warm-up failed ({response.status_code}): {response.text[:300]}")


async def chat_stream(messages: list[dict], temperature: float = 0.2) -> AsyncIterator[str]:
    """Yields content pieces. Thinking mode is turned off for faster answers."""
    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "stream": True,
        "think": False,
        "options": {"temperature": temperature, "top_p": 0.9, "num_ctx": CHAT_CONTEXT, "num_predict": 700},
    }
    async with _client(timeout=300.0) as client:
        for attempt in range(2):
            async with client.stream("POST", "/api/chat", json=payload) as response:
                if response.status_code != 200:
                    body = (await response.aread()).decode(errors="replace")
                    # Older models reject the "think" flag: retry once without it.
                    if attempt == 0 and "think" in body.lower():
                        payload.pop("think", None)
                        continue
                    raise LLMError(f"Chat failed ({response.status_code}): {body[:300]}")
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    chunk = json.loads(line)
                    if chunk.get("error"):
                        raise LLMError(chunk["error"])
                    piece = (chunk.get("message") or {}).get("content") or ""
                    if piece:
                        yield piece
                    if chunk.get("done"):
                        return
                return


async def list_models() -> list[str]:
    # Short: the container health check waits for this answer, and the site must run without the AI.
    async with _client(timeout=3.0, connect=1.0) as client:
        response = await client.get("/api/tags")
    response.raise_for_status()
    return [m.get("name", "") for m in response.json().get("models", [])]
