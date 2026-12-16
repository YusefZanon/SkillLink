import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models import Activity, Notification, User
from app.schemas.common import CamelModel

router = APIRouter(tags=["notifications"])


class NotificationOut(CamelModel):
    id: uuid.UUID
    title: str
    message: str
    link: str | None
    is_read: bool
    created_at: datetime


class NotificationList(CamelModel):
    items: list[NotificationOut]
    unread_count: int


class ActivityOut(CamelModel):
    id: uuid.UUID
    type: str
    title: str
    description: str
    created_at: datetime


async def _unread(db: AsyncSession, user_id: uuid.UUID) -> int:
    return await db.scalar(
        select(func.count()).select_from(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
    )


@router.get("/notifications", response_model=NotificationList)
async def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.scalars(
        select(Notification).where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc()).limit(limit)
    )).all()
    return NotificationList(items=[NotificationOut.model_validate(r) for r in rows],
                            unread_count=await _unread(db, user.id))


@router.post("/notifications/{notification_id}/read", response_model=NotificationList)
async def mark_read(notification_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        update(Notification).where(Notification.id == notification_id, Notification.user_id == user.id)
        .values(is_read=True)
    )
    if not result.rowcount:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notification not found.")
    await db.commit()
    return await list_notifications(limit=30, user=user, db=db)


@router.post("/notifications/read-all", response_model=NotificationList)
async def mark_all_read(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await db.execute(update(Notification).where(Notification.user_id == user.id).values(is_read=True))
    await db.commit()
    return await list_notifications(limit=30, user=user, db=db)


@router.get("/activities", response_model=list[ActivityOut])
async def list_activities(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.scalars(
        select(Activity).where(Activity.user_id == user.id)
        .order_by(Activity.created_at.desc()).limit(limit)
    )).all()
    return [ActivityOut.model_validate(r) for r in rows]
