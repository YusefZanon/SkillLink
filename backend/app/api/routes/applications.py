import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_client, require_freelancer
from app.db.session import get_db
from app.models import Application, User
from app.schemas.job import ApplicationOut, ApplicationStatusIn
from app.services import applications as app_service
from app.services.jobs import applications_to_out

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("/mine", response_model=list[ApplicationOut])
async def my_applications(freelancer: User = Depends(require_freelancer), db: AsyncSession = Depends(get_db)):
    apps = (await db.scalars(
        select(Application).where(Application.freelancer_id == freelancer.id)
        .order_by(Application.created_at.desc())
    )).all()
    return await applications_to_out(db, list(apps))


@router.post("/{application_id}/withdraw", response_model=ApplicationOut)
async def withdraw(
    application_id: uuid.UUID, freelancer: User = Depends(require_freelancer), db: AsyncSession = Depends(get_db),
):
    application = await app_service.withdraw(db, freelancer, application_id)
    application = await db.get(Application, application.id, populate_existing=True)
    return (await applications_to_out(db, [application]))[0]


@router.patch("/{application_id}/status", response_model=ApplicationOut)
async def change_status(
    application_id: uuid.UUID, data: ApplicationStatusIn,
    client: User = Depends(require_client), db: AsyncSession = Depends(get_db),
):
    application = await app_service.change_status(db, client, application_id, data.status)
    application = await db.get(Application, application.id, populate_existing=True)
    return (await applications_to_out(db, [application]))[0]
