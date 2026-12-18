import asyncio
import json
import logging
import time
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.ratelimit import SlidingWindowLimiter
from app.db.session import SessionLocal, get_db
from app.models import AiChatMessage, AiChatSession, KbDocument, User
from app.schemas.common import CamelModel
from app.services import llm, rag
from app.services.realtime import run_in_background
from app.services.wallet import NOT_ENOUGH_TOKENS, change_tokens, lock_user

router = APIRouter(prefix="/assistant", tags=["assistant"])
log = logging.getLogger(__name__)

limiter = SlidingWindowLimiter(settings.assistant_rate_limit_per_minute)


class ChatIn(CamelModel):
    message: str = Field(min_length=1)
    session_id: uuid.UUID | None = None

    @field_validator("message")
    @classmethod
    def clean(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty.")
        if len(value) > settings.max_question_length:
            raise ValueError(f"Question is too long (max {settings.max_question_length} characters).")
        return value


class SessionOut(CamelModel):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageOut(CamelModel):
    id: uuid.UUID
    role: str
    content: str
    sources: list | None
    created_at: datetime


class DocOut(CamelModel):
    slug: str
    language: str
    title: str
    content: str


def _sse(event: str, data) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n".encode()


async def _get_session(db: AsyncSession, user: User, session_id: uuid.UUID) -> AiChatSession:
    session = await db.get(AiChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Chat not found.")
    return session


async def _charge(user_id: uuid.UUID, session_id: uuid.UUID) -> bool:
    """Takes the price of one answer. Returns False when the balance is too low."""
    async with SessionLocal() as db:
        user = await lock_user(db, user_id)
        if user.token_balance < settings.assistant_token_cost:
            return False
        await change_tokens(db, user, -settings.assistant_token_cost, "spent", "AI Assistant answer", session_id)
        await db.commit()
        return True


async def _refund(user_id: uuid.UUID, session_id: uuid.UUID) -> None:
    async with SessionLocal() as db:
        user = await lock_user(db, user_id)
        await change_tokens(db, user, settings.assistant_token_cost, "refund",
                            "Refund: the AI Assistant could not answer", session_id)
        await db.commit()


@router.post("/chat")
async def chat(data: ChatIn, request: Request, user: User = Depends(get_current_user),
               db: AsyncSession = Depends(get_db)):
    if not limiter.allow(str(user.id)):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            "You're sending questions too quickly. Please wait a minute.")

    # Only answers written by the model cost tokens: greetings, refusals and failures are free.
    costs_tokens = user.role != "admin" and not rag.is_greeting(data.message)
    if costs_tokens and user.token_balance < settings.assistant_token_cost:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, NOT_ENOUGH_TOKENS)

    if data.session_id:
        session = await _get_session(db, user, data.session_id)
    else:
        session = AiChatSession(id=uuid.uuid4(), user_id=user.id, title=data.message[:80])
        db.add(session)
        await db.flush()  # the session row must exist before its first message is inserted
    history_rows = (await db.scalars(
        select(AiChatMessage).where(AiChatMessage.session_id == session.id)
        .order_by(AiChatMessage.created_at.desc()).limit(2 * settings.rag_history_turns)
    )).all() if data.session_id else []
    history = [{"role": m.role, "content": m.content} for m in reversed(history_rows)]
    db.add(AiChatMessage(session_id=session.id, role="user", content=data.message))
    await db.commit()

    session_id, user_id, role, question = session.id, user.id, user.role, data.message
    language = rag.detect_language(question)

    async def stream():
        started = time.perf_counter()
        yield _sse("meta", {"sessionId": str(session_id), "language": language})
        answer_parts: list[str] = []
        sources: list[dict] = []
        charged = False
        try:
            if rag.is_greeting(question):
                answer_parts.append(rag.GREETING_REPLY[language])
                yield _sse("token", {"t": answer_parts[-1]})
            else:
                async with SessionLocal() as search_db:
                    chunks = await rag.retrieve(search_db, question, language)
                relevant = [c for c in chunks if c.similarity >= settings.rag_min_similarity]
                if not relevant:
                    answer_parts.append(rag.REFUSAL_REPLY[language])
                    yield _sse("token", {"t": answer_parts[-1]})
                elif costs_tokens and not (charged := await _charge(user_id, session_id)):
                    answer_parts.append(rag.NO_TOKENS_REPLY[language])
                    yield _sse("error", {"message": answer_parts[-1]})
                else:
                    messages = rag.build_messages(question, language, role, relevant, history)
                    first = True
                    async for piece in llm.chat_stream(messages):
                        if first:
                            log.info("assistant first token after %.2fs", time.perf_counter() - started)
                            first = False
                        answer_parts.append(piece)
                        yield _sse("token", {"t": piece})
                        if await request.is_disconnected():
                            break
                    if not "".join(answer_parts).strip():
                        raise llm.LLMError("The model returned an empty answer.")
                    sources = rag.sources_from(relevant)
        except (asyncio.CancelledError, GeneratorExit):
            # The user left. Nothing was shown yet, so nothing is charged.
            if charged and not answer_parts:
                run_in_background(_refund(user_id, session_id))
            raise
        except Exception:  # noqa: BLE001
            log.exception("Assistant failed")
            if charged:
                await _refund(user_id, session_id)
                charged = False
            answer_parts = [rag.ERROR_REPLY[language]]
            sources = []
            yield _sse("error", {"message": rag.ERROR_REPLY[language]})

        answer = "".join(answer_parts).strip() or rag.ERROR_REPLY[language]
        yield _sse("sources", sources)
        async with SessionLocal() as save_db:
            message = AiChatMessage(session_id=session_id, role="assistant", content=answer, sources=sources)
            save_db.add(message)
            chat_session = await save_db.get(AiChatSession, session_id)
            if chat_session:
                chat_session.updated_at = datetime.now(chat_session.updated_at.tzinfo)
            await save_db.commit()
            message_id = message.id
        yield _sse("done", {"messageId": str(message_id), "elapsed": round(time.perf_counter() - started, 2),
                            "tokensCharged": settings.assistant_token_cost if charged else 0})

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/sessions", response_model=list[SessionOut])
async def sessions(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(
        select(AiChatSession).where(AiChatSession.user_id == user.id)
        .order_by(AiChatSession.updated_at.desc()).limit(50)
    )).all()
    return [SessionOut.model_validate(r) for r in rows]


@router.get("/sessions/{session_id}", response_model=list[ChatMessageOut])
async def session_messages(session_id: uuid.UUID, user: User = Depends(get_current_user),
                           db: AsyncSession = Depends(get_db)):
    await _get_session(db, user, session_id)
    rows = (await db.scalars(
        select(AiChatMessage).where(AiChatMessage.session_id == session_id).order_by(AiChatMessage.created_at)
    )).all()
    return [ChatMessageOut.model_validate(r) for r in rows]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: uuid.UUID, user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    await _get_session(db, user, session_id)
    await db.execute(delete(AiChatSession).where(AiChatSession.id == session_id))
    await db.commit()


@router.get("/docs/{language}/{slug}", response_model=DocOut)
async def read_doc(language: str, slug: str, _: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    document = (await db.scalars(
        select(KbDocument).where(KbDocument.slug == slug, KbDocument.language == language)
    )).first()
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Guide page not found.")
    return DocOut(slug=document.slug, language=document.language, title=document.title, content=document.content)
