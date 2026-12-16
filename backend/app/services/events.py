"""Creates notifications/activities and queues real-time pushes until the DB commit succeeds."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Activity, Notification

_PENDING_KEY = "pending_ws_events"


def notify(db: AsyncSession, user_id: uuid.UUID, title: str, message: str, link: str | None = None) -> Notification:
    notification = Notification(id=uuid.uuid4(), user_id=user_id, title=title, message=message, link=link)
    db.add(notification)
    queue_ws_event(db, user_id, {
        "type": "notification.new",
        "notification": {"id": str(notification.id), "title": title, "message": message, "link": link},
    })
    return notification


def record_activity(db: AsyncSession, user_id: uuid.UUID, type_: str, title: str, description: str) -> None:
    db.add(Activity(user_id=user_id, type=type_, title=title, description=description))


def queue_ws_event(db: AsyncSession, user_id: uuid.UUID, event: dict) -> None:
    db.info.setdefault(_PENDING_KEY, []).append((user_id, event))


async def flush_ws_events(db: AsyncSession) -> None:
    """Call after a successful commit to push the queued events."""
    from app.services.realtime import manager

    events = db.info.pop(_PENDING_KEY, [])
    for user_id, event in events:
        await manager.send_to_user(user_id, event)


async def commit_and_push(db: AsyncSession) -> None:
    await db.commit()
    await flush_ws_events(db)
