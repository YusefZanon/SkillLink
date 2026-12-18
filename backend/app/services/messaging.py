import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Conversation, ConversationParticipant, Job, Message, User
from app.services.jobs import company_name
from app.services.realtime import manager


async def participant_ids_for_application(db: AsyncSession, application: Application) -> tuple[uuid.UUID, uuid.UUID]:
    job = application.job or await db.get(Job, application.job_id)
    return application.freelancer_id, job.client_id


async def get_or_create_conversation(db: AsyncSession, user: User, application_id: uuid.UUID) -> Conversation:
    application = await db.get(Application, application_id)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found.")
    freelancer_id, client_id = await participant_ids_for_application(db, application)
    if user.id not in (freelancer_id, client_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You are not part of this application.")
    if application.status == "withdrawn":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This application was withdrawn.")

    existing = (await db.scalars(select(Conversation).where(Conversation.application_id == application_id))).first()
    if existing:
        return existing

    conversation_id = uuid.uuid4()
    result = await db.execute(
        insert(Conversation).values(id=conversation_id, application_id=application_id)
        .on_conflict_do_nothing(index_elements=["application_id"])
    )
    if result.rowcount:
        await db.execute(insert(ConversationParticipant).values([
            {"conversation_id": conversation_id, "user_id": freelancer_id},
            {"conversation_id": conversation_id, "user_id": client_id},
        ]))
    await db.commit()
    return (await db.scalars(
        select(Conversation).where(Conversation.application_id == application_id)
        .execution_options(populate_existing=True)
    )).one()


async def get_conversation_for_user(db: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID) -> Conversation:
    conversation = await db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")
    if user_id not in {p.user_id for p in conversation.participants}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You are not part of this conversation.")
    return conversation


def other_participant_id(conversation: Conversation, user_id: uuid.UUID) -> uuid.UUID:
    return next(p.user_id for p in conversation.participants if p.user_id != user_id)


async def conversation_summaries(db: AsyncSession, user: User, conversation_ids: list[uuid.UUID] | None = None) -> list[dict]:
    me = ConversationParticipant
    stmt = (
        select(Conversation)
        .join(me, and_(me.conversation_id == Conversation.id, me.user_id == user.id))
        .order_by(func.coalesce(Conversation.last_message_at, Conversation.created_at).desc())
    )
    if conversation_ids is not None:
        stmt = stmt.where(Conversation.id.in_(conversation_ids))
    conversations = (await db.scalars(stmt)).all()
    if not conversations:
        return []
    ids = [c.id for c in conversations]

    # Last message of each conversation.
    last_rows = (await db.execute(
        select(Message).distinct(Message.conversation_id)
        .where(Message.conversation_id.in_(ids))
        .order_by(Message.conversation_id, Message.created_at.desc())
    )).scalars().all()
    last_by_conv = {m.conversation_id: m for m in last_rows}

    # Unread counts (messages from the other person after my last_read_at).
    unread_rows = (await db.execute(
        select(Message.conversation_id, func.count())
        .join(me, and_(me.conversation_id == Message.conversation_id, me.user_id == user.id))
        .where(Message.conversation_id.in_(ids), Message.sender_id != user.id,
               Message.created_at > func.coalesce(me.last_read_at, datetime(1970, 1, 1, tzinfo=UTC)))
        .group_by(Message.conversation_id)
    )).all()
    unread = dict(unread_rows)

    other_ids = {other_participant_id(c, user.id) for c in conversations}
    others = {u.id: u for u in (await db.scalars(select(User).where(User.id.in_(other_ids)))).all()}

    summaries = []
    for c in conversations:
        other = others[other_participant_id(c, user.id)]
        other_part = next(p for p in c.participants if p.user_id == other.id)
        last = last_by_conv.get(c.id)
        application = c.application
        summaries.append({
            "id": c.id,
            "application_id": application.id,
            "application_status": application.status,
            "job_id": application.job_id,
            "job_title": application.job.title,
            "job_status": application.job.status,
            "other_user": {
                "id": other.id,
                "full_name": other.full_name,
                "avatar": other.initials,
                "role": other.role,
                "subtitle": (company_name(other) if other.role == "client"
                             else (other.freelancer_profile.title if other.freelancer_profile else "")),
                "is_verified": other.is_verified,
                "online": manager.is_online(other.id),
                "last_seen_at": other.last_seen_at,
            },
            "other_last_read_at": other_part.last_read_at,
            "last_message": ({"id": last.id, "body": last.body, "sender_id": last.sender_id,
                              "created_at": last.created_at} if last else None),
            "unread_count": unread.get(c.id, 0),
            "last_message_at": c.last_message_at,
            "created_at": c.created_at,
        })
    return summaries


async def send_message(db: AsyncSession, user: User, conversation_id: uuid.UUID, body: str) -> Message:
    conversation = await get_conversation_for_user(db, user.id, conversation_id)
    if conversation.application.status == "withdrawn":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This application was withdrawn; the conversation is closed.")
    message = Message(id=uuid.uuid4(), conversation_id=conversation.id, sender_id=user.id, body=body)
    db.add(message)
    await db.flush()
    await db.execute(update(Conversation).where(Conversation.id == conversation.id)
                     .values(last_message_at=message.created_at))
    await db.execute(update(ConversationParticipant)
                     .where(ConversationParticipant.conversation_id == conversation.id,
                            ConversationParticipant.user_id == user.id)
                     .values(last_read_at=message.created_at))
    await db.commit()

    event = {"type": "message.new", "message": message_to_dict(message)}
    for participant in conversation.participants:
        await manager.send_to_user(participant.user_id, event)
    return message


async def mark_read(db: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID) -> datetime:
    conversation = await get_conversation_for_user(db, user_id, conversation_id)
    now = datetime.now(UTC)
    await db.execute(update(ConversationParticipant)
                     .where(ConversationParticipant.conversation_id == conversation.id,
                            ConversationParticipant.user_id == user_id)
                     .values(last_read_at=now))
    await db.commit()
    await manager.send_to_user(other_participant_id(conversation, user_id), {
        "type": "message.read",
        "conversationId": str(conversation.id),
        "userId": str(user_id),
        "readAt": now.isoformat(),
    })
    return now


def message_to_dict(message: Message) -> dict:
    return {
        "id": str(message.id),
        "conversationId": str(message.conversation_id),
        "senderId": str(message.sender_id),
        "body": message.body,
        "createdAt": message.created_at.isoformat(),
    }


async def contact_ids(db: AsyncSession, user_id: uuid.UUID) -> set[uuid.UUID]:
    mine = select(ConversationParticipant.conversation_id).where(ConversationParticipant.user_id == user_id)
    rows = await db.scalars(
        select(ConversationParticipant.user_id)
        .where(ConversationParticipant.conversation_id.in_(mine), ConversationParticipant.user_id != user_id)
    )
    return set(rows.all())
