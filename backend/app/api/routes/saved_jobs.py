import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_freelancer
from app.db.session import get_db
from app.models import Job, SavedJob, User
from app.schemas.job import JobOut
from app.services.events import record_activity
from app.services.jobs import get_job_or_404, get_visible_job, jobs_to_out

router = APIRouter(prefix="/saved-jobs", tags=["saved jobs"])


@router.get("", response_model=list[JobOut])
async def list_saved(freelancer: User = Depends(require_freelancer), db: AsyncSession = Depends(get_db)):
    jobs = (await db.scalars(
        select(Job).join(SavedJob, SavedJob.job_id == Job.id)
        .where(SavedJob.user_id == freelancer.id).order_by(SavedJob.created_at.desc())
    )).all()
    return await jobs_to_out(db, list(jobs), freelancer)


@router.post("/{job_id}", response_model=JobOut)
async def save_job(job_id: uuid.UUID, freelancer: User = Depends(require_freelancer), db: AsyncSession = Depends(get_db)):
    job = await get_visible_job(db, job_id, freelancer)
    result = await db.execute(
        insert(SavedJob).values(user_id=freelancer.id, job_id=job.id).on_conflict_do_nothing()
    )
    if result.rowcount:
        record_activity(db, freelancer.id, "saved", "Job saved", job.title)
    await db.commit()
    return (await jobs_to_out(db, [job], freelancer))[0]


@router.delete("/{job_id}", response_model=JobOut)
async def unsave_job(job_id: uuid.UUID, freelancer: User = Depends(require_freelancer), db: AsyncSession = Depends(get_db)):
    job = await get_job_or_404(db, job_id)
    await db.execute(delete(SavedJob).where(SavedJob.user_id == freelancer.id, SavedJob.job_id == job.id))
    await db.commit()
    return (await jobs_to_out(db, [job], freelancer))[0]
