import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import get_current_user, require_client, require_freelancer
from app.db.session import get_db
from app.models import Application, ClientProfile, Job, Skill, User, job_skills
from app.schemas.common import Message, Page
from app.schemas.job import (
    ApplicantOut, ApplicationOut, ApplyIn, JobIn, JobOut, JobUpdateIn,
)
from app.services import applications as app_service
from app.services.events import commit_and_push, notify, record_activity
from app.services.jobs import (
    applicants_to_out, applications_to_out, get_job_or_404, get_owned_job, get_visible_job, job_to_out, jobs_to_out,
    open_job_conditions,
)
from app.services.users import get_or_create_skills

router = APIRouter(prefix="/jobs", tags=["jobs"])

SortKey = Literal["latest", "oldest", "budget_high", "budget_low", "tokens_low"]
SORTS = {
    "latest": (Job.created_at.desc(),),
    "oldest": (Job.created_at.asc(),),
    "budget_high": (Job.budget_max.desc(), Job.created_at.desc()),
    "budget_low": (Job.budget_min.asc(), Job.created_at.desc()),
    "tokens_low": (Job.tokens_required.asc(), Job.created_at.desc()),
}


def _search(text: str):
    """Matches the title, description, category, skills, company and client name."""
    escaped = text.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    return or_(
        Job.title.ilike(pattern),
        Job.description.ilike(pattern),
        Job.category.ilike(pattern),
        Job.id.in_(select(job_skills.c.job_id).join(Skill, Skill.id == job_skills.c.skill_id)
                   .where(Skill.name.ilike(pattern))),
        Job.client_id.in_(select(ClientProfile.user_id).where(ClientProfile.company_name.ilike(pattern))),
        Job.client_id.in_(select(User.id).where(User.full_name.ilike(pattern))),
    )


@router.get("", response_model=Page[JobOut])
async def list_jobs(
    q: str | None = Query(default=None, max_length=100),
    category: str | None = None,
    work_type: str | None = Query(default=None, alias="workType"),
    payment_type: str | None = Query(default=None, alias="paymentType"),
    experience_level: str | None = Query(default=None, alias="experienceLevel"),
    sort: SortKey = "latest",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conditions = open_job_conditions()
    if q and q.strip():
        conditions.append(_search(q))
    if category:
        conditions.append(Job.category == category)
    if work_type:
        conditions.append(Job.work_type == work_type)
    if payment_type:
        conditions.append(Job.payment_type == payment_type)
    if experience_level:
        conditions.append(Job.experience_level == experience_level)

    order = ((Job.featured.desc(),) if sort == "latest" else ()) + SORTS[sort] + (Job.id,)
    total = await db.scalar(select(func.count()).select_from(Job).where(*conditions))
    jobs = (await db.scalars(
        select(Job).where(*conditions)
        .order_by(*order)
        .offset((page - 1) * page_size).limit(page_size)
    )).all()
    return Page(items=await jobs_to_out(db, list(jobs), user), total=total, page=page, page_size=page_size)


@router.get("/mine", response_model=list[JobOut])
async def my_jobs(client: User = Depends(require_client), db: AsyncSession = Depends(get_db)):
    jobs = (await db.scalars(
        select(Job).where(Job.client_id == client.id).order_by(Job.created_at.desc())
    )).all()
    return await jobs_to_out(db, list(jobs), client)


@router.get("/{job_id}", response_model=JobOut)
async def get_job(job_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await job_to_out(db, await get_visible_job(db, job_id, user), user)


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_job(data: JobIn, client: User = Depends(require_client), db: AsyncSession = Depends(get_db)):
    job = Job(
        id=uuid.uuid4(),
        client_id=client.id,
        title=data.title,
        description=data.description,
        category=data.category,
        work_type=data.work_type,
        budget_min=data.budget_min,
        budget_max=data.budget_max,
        payment_type=data.payment_type,
        experience_level=data.experience_level,
        tokens_required=settings.application_token_cost,
        deadline=data.deadline,
        status="pending",
    )
    job.skills = await get_or_create_skills(db, data.skills)
    db.add(job)
    record_activity(db, client.id, "submitted", "Project sent for approval", job.title)
    await db.commit()
    return await job_to_out(db, await get_job_or_404(db, job.id), client)


@router.put("/{job_id}", response_model=JobOut)
async def update_job(
    job_id: uuid.UUID, data: JobUpdateIn,
    client: User = Depends(require_client), db: AsyncSession = Depends(get_db),
):
    job = await get_owned_job(db, job_id, client, lock=True)
    if job.status not in ("pending", "open", "rejected"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "This project can no longer be edited because work has started or it is finished.")
    before = (job.title, job.description, job.category)
    changes = data.model_dump(exclude_unset=True)
    skills = changes.pop("skills", None)
    for field, value in changes.items():
        if value is None and field != "deadline":
            continue
        setattr(job, field, value)
    if job.budget_max < job.budget_min:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                            "Maximum budget must be greater than or equal to the minimum budget.")
    if skills is not None:
        job.skills = await get_or_create_skills(db, skills)
    # New wording must be approved again; otherwise an approved job could be turned into anything.
    if job.status == "rejected" or (job.title, job.description, job.category) != before:
        job.status = "pending"
        job.review_note = ""
    await db.commit()
    return await job_to_out(db, await get_job_or_404(db, job.id), client)


@router.delete("/{job_id}", response_model=Message)
async def delete_job(job_id: uuid.UUID, client: User = Depends(require_client), db: AsyncSession = Depends(get_db)):
    job = await get_owned_job(db, job_id, client, lock=True)
    has_applications = await db.scalar(select(Application.id).where(Application.job_id == job.id).limit(1))
    if not has_applications:
        await db.execute(delete(Job).where(Job.id == job.id))
        await db.commit()
        return Message(message="Job deleted.")
    if job.status == "in_progress":
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "This job is in progress. Mark it as completed instead of deleting it.")
    if job.status in ("completed", "closed"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This job is already finished.")
    refunded = await app_service.close_job(db, job, "closed", "closed by the client")
    record_activity(db, client.id, "closed", "Job closed", job.title)
    await commit_and_push(db)
    return Message(message=f"Job closed. {refunded} pending applicant(s) were refunded.")


@router.post("/{job_id}/complete", response_model=JobOut)
async def complete_job(job_id: uuid.UUID, client: User = Depends(require_client), db: AsyncSession = Depends(get_db)):
    job = await get_owned_job(db, job_id, client, lock=True)
    if job.status != "in_progress":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only jobs in progress can be marked as completed.")
    job.status = "completed"
    accepted = (await db.scalars(
        select(Application).where(Application.job_id == job.id, Application.status == "accepted")
    )).all()
    for application in accepted:
        notify(db, application.freelancer_id, "Job completed",
               f"The client marked \"{job.title}\" as completed. Great work!", "/applications")
        record_activity(db, application.freelancer_id, "completed", "Job completed", job.title)
    record_activity(db, client.id, "completed", "Project completed", job.title)
    await commit_and_push(db)
    return await job_to_out(db, await get_job_or_404(db, job.id), client)


# ---- Applications attached to a job ----

@router.post("/{job_id}/apply", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
async def apply(
    job_id: uuid.UUID, data: ApplyIn | None = None,
    freelancer: User = Depends(require_freelancer), db: AsyncSession = Depends(get_db),
):
    application = await app_service.apply_to_job(db, freelancer, job_id, data.cover_letter if data else "")
    application = await db.get(Application, application.id, populate_existing=True)
    return (await applications_to_out(db, [application]))[0]


@router.get("/{job_id}/applications", response_model=list[ApplicantOut])
async def job_applications(
    job_id: uuid.UUID, client: User = Depends(require_client), db: AsyncSession = Depends(get_db),
):
    job = await get_owned_job(db, job_id, client)
    apps = (await db.scalars(
        select(Application).where(Application.job_id == job.id, Application.status != "withdrawn")
        .order_by(Application.created_at.desc())
    )).all()
    return await applicants_to_out(db, list(apps))
