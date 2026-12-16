import logging
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import update

from app.core.deps import user_from_access_token
from app.db.session import SessionLocal
from app.models import User
from app.services import messaging
from app.services.realtime import manager, run_in_background

router = APIRouter()
log = logging.getLogger(__name__)

CLOSE_UNAUTHORIZED = 4401


async def _broadcast_presence(user_id: uuid.UUID, online: bool) -> None:
    async with SessionLocal() as db:
        contacts = await messaging.contact_ids(db, user_id)
        if not online:
            await db.execute(update(User).where(User.id == user_id).values(last_seen_at=datetime.now(UTC)))
            await db.commit()
    event = {"type": "presence", "userId": str(user_id), "online": online}
    for contact in contacts:
        await manager.send_to_user(contact, event)


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str | None = None):
    await websocket.accept()
    async with SessionLocal() as db:
        user = await user_from_access_token(db, token)
        user_id = user.id if user else None
        role = user.role if user else None
    if user_id is None or role == "admin":
        await websocket.close(code=CLOSE_UNAUTHORIZED)
        return

    came_online = manager.connect(user_id, websocket)
    if came_online:
        await _broadcast_presence(user_id, True)
    await websocket.send_json({"type": "ready", "userId": str(user_id)})

    try:
        while True:
            data = await websocket.receive_json()
            kind = data.get("type") if isinstance(data, dict) else None
            if kind == "ping":
                await websocket.send_json({"type": "pong"})
                continue
            try:
                conversation_id = uuid.UUID(str(data.get("conversationId")))
            except (ValueError, TypeError, AttributeError):
                continue

            async with SessionLocal() as db:
                # Re-check the account on every action so suspensions take effect immediately.
                current = await db.get(User, user_id)
                if current is None or not current.is_active:
                    await websocket.close(code=CLOSE_UNAUTHORIZED)
                    break
                try:
                    if kind == "typing":
                        conversation = await messaging.get_conversation_for_user(db, user_id, conversation_id)
                        await manager.send_to_user(
                            messaging.other_participant_id(conversation, user_id),
                            {"type": "typing", "conversationId": str(conversation_id), "userId": str(user_id),
                             "isTyping": bool(data.get("isTyping", True))},
                        )
                    elif kind == "read":
                        await messaging.mark_read(db, user_id, conversation_id)
                except HTTPException:
                    await websocket.send_json({"type": "error", "message": "Not allowed."})
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        log.exception("WebSocket error for user %s", user_id)
    finally:
        if manager.disconnect(user_id, websocket):
            # Own task: this handler may be cancelled while closing.
            run_in_background(_broadcast_presence(user_id, False))
