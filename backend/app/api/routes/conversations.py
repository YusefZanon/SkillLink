import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import require_roles
from app.db.session import get_db
from app.models import Message, User
from app.schemas.common import CamelModel
from app.services import messaging

router = APIRouter(prefix="/conversations", tags=["messaging"])

participant = require_roles("freelancer", "client")


class OtherUserOut(CamelModel):
    id: uuid.UUID
    full_name: str
    avatar: str
    role: str
    subtitle: str
    is_verified: bool = False
    online: bool
    last_seen_at: datetime | None


class LastMessageOut(CamelModel):
    id: uuid.UUID
    body: str
    sender_id: uuid.UUID
    created_at: datetime


class ConversationOut(CamelModel):
    id: uuid.UUID
    application_id: uuid.UUID
    application_status: str
    job_id: uuid.UUID
    job_title: str
    job_status: str
    other_user: OtherUserOut
    other_last_read_at: datetime | None
    last_message: LastMessageOut | None
    unread_count: int
    last_message_at: datetime | None
    created_at: datetime


class MessageOut(CamelModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    body: str
    created_at: datetime


class StartConversationIn(CamelModel):
    application_id: uuid.UUID


class SendMessageIn(CamelModel):
    body: str = Field(min_length=1)

    @field_validator("body")
    @classmethod
    def clean(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty.")
        if len(value) > settings.max_message_length:
            raise ValueError(f"Message is too long (max {settings.max_message_length} characters).")
        return value


class ReadOut(CamelModel):
    read_at: datetime


class UnreadOut(CamelModel):
    unread: int


@router.get("", response_model=list[ConversationOut])
async def list_conversations(user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    return await messaging.conversation_summaries(db, user)


@router.get("/unread-count", response_model=UnreadOut)
async def unread_count(user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    summaries = await messaging.conversation_summaries(db, user)
    return UnreadOut(unread=sum(s["unread_count"] for s in summaries))


@router.post("", response_model=ConversationOut)
async def start_conversation(
    data: StartConversationIn, user: User = Depends(participant), db: AsyncSession = Depends(get_db),
):
    conversation = await messaging.get_or_create_conversation(db, user, data.application_id)
    return (await messaging.conversation_summaries(db, user, [conversation.id]))[0]


@router.get("/{conversation_id}", response_model=ConversationOut)
async def get_conversation(
    conversation_id: uuid.UUID, user: User = Depends(participant), db: AsyncSession = Depends(get_db),
):
    await messaging.get_conversation_for_user(db, user.id, conversation_id)
    return (await messaging.conversation_summaries(db, user, [conversation_id]))[0]


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
async def list_messages(
    conversation_id: uuid.UUID,
    before: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    user: User = Depends(participant),
    db: AsyncSession = Depends(get_db),
):
    """Returns up to `limit` messages older than `before`, oldest first."""
    await messaging.get_conversation_for_user(db, user.id, conversation_id)
    stmt = select(Message).where(Message.conversation_id == conversation_id)
    if before is not None:
        if before.tzinfo is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "`before` must include a timezone.")
        stmt = stmt.where(Message.created_at < before)
    rows = (await db.scalars(stmt.order_by(Message.created_at.desc(), Message.id.desc()).limit(limit))).all()
    return [MessageOut.model_validate(m) for m in reversed(rows)]


@router.post("/{conversation_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
async def send_message(
    conversation_id: uuid.UUID, data: SendMessageIn,
    user: User = Depends(participant), db: AsyncSession = Depends(get_db),
):
    message = await messaging.send_message(db, user, conversation_id, data.body)
    return MessageOut.model_validate(message)


@router.post("/{conversation_id}/read", response_model=ReadOut)
async def mark_read(conversation_id: uuid.UUID, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    return ReadOut(read_at=await messaging.mark_read(db, user.id, conversation_id))
