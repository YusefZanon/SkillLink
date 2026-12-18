import uuid
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Conversation, Job, SavedJob, User
from app.schemas.job import ApplicantOut, ApplicationOut, JobOut
from app.services.users import to_public_user

ACTIVE_APPLICATION_STATUSES = ("under_review", "shortlisted", "accepted")


def open_job_conditions() -> list:
    """What freelancers can see and apply to: approved, not past the deadline, client not suspended."""
    return [
        Job.status == "open",
        or_(Job.deadline.is_(None), Job.deadline >= date.today()),
        Job.client_id.in_(select(User.id).where(User.is_active.is_(True))),
    ]


def why_not_accepting(job: Job) -> str | None:
    """The same rules as open_job_conditions for one loaded job. None means it accepts applications."""
    if job.status != "open" or not job.client.is_active:
        return "This job is no longer accepting applications."
    if job.deadline is not None and job.deadline < date.today():
        return "The deadline for this job has passed."
    return None


def budget_label(job: Job) -> str:
    suffix = " / hr" if job.payment_type == "hourly" else ""
    if job.budget_min == job.budget_max:
        return f"${job.budget_max:,}{suffix}"
    return f"${job.budget_min:,} - ${job.budget_max:,}{suffix}"


def company_name(client: User) -> str:
    if client.client_profile and client.client_profile.company_name:
        return client.client_profile.company_name
    return client.full_name


async def jobs_to_out(db: AsyncSession, jobs: list[Job], viewer: User | None) -> list[JobOut]:
    if not jobs:
        return []
    ids = [j.id for j in jobs]
    counts = dict((await db.execute(
        select(Application.job_id, func.count())
        .where(Application.job_id.in_(ids), Application.status != "withdrawn")
        .group_by(Application.job_id)
    )).all())

    saved: set[uuid.UUID] = set()
    my_status: dict[uuid.UUID, str] = {}
    if viewer is not None and viewer.role == "freelancer":
        saved = set((await db.scalars(
            select(SavedJob.job_id).where(SavedJob.user_id == viewer.id, SavedJob.job_id.in_(ids))
        )).all())
        my_status = dict((await db.execute(
            select(Application.job_id, Application.status)
            .where(Application.freelancer_id == viewer.id, Application.job_id.in_(ids))
        )).all())

    return [
        JobOut(
            id=j.id,
            client_id=j.client_id,
            title=j.title,
            description=j.description,
            category=j.category,
            work_type=j.work_type,
            budget_min=j.budget_min,
            budget_max=j.budget_max,
            budget_label=budget_label(j),
            payment_type=j.payment_type,
            experience_level=j.experience_level,
            tokens_required=j.tokens_required,
            status=j.status,
            featured=j.featured,
            deadline=j.deadline,
            created_at=j.created_at,
            skills=[s.name for s in j.skills],
            company=company_name(j.client),
            client_name=j.client.full_name,
            client_verified=j.client.is_verified,
            accepts_applications=why_not_accepting(j) is None,
            review_note=j.review_note if viewer and (viewer.id == j.client_id or viewer.role == "admin") else "",
            applicants_count=counts.get(j.id, 0),
            is_saved=j.id in saved,
            my_application_status=my_status.get(j.id),
        )
        for j in jobs
    ]


async def job_to_out(db: AsyncSession, job: Job, viewer: User | None) -> JobOut:
    return (await jobs_to_out(db, [job], viewer))[0]


async def get_job_or_404(db: AsyncSession, job_id: uuid.UUID, lock: bool = False) -> Job:
    job = await db.get(Job, job_id, populate_existing=True, with_for_update=True if lock else None)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found.")
    return job


async def get_visible_job(db: AsyncSession, job_id: uuid.UUID, viewer: User) -> Job:
    """Jobs that are not open are only visible to their owner, administrators and people who applied."""
    job = await get_job_or_404(db, job_id)
    if why_not_accepting(job) is None or viewer.role == "admin" or job.client_id == viewer.id:
        return job
    applied = await db.scalar(
        select(Application.id).where(Application.job_id == job_id, Application.freelancer_id == viewer.id)
    )
    if not applied:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found.")
    return job


async def get_owned_job(db: AsyncSession, job_id: uuid.UUID, client: User, lock: bool = False) -> Job:
    job = await get_job_or_404(db, job_id, lock)
    if job.client_id != client.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only manage your own jobs.")
    return job


async def _conversation_ids(db: AsyncSession, application_ids: list[uuid.UUID]) -> dict[uuid.UUID, uuid.UUID]:
    if not application_ids:
        return {}
    rows = await db.execute(
        select(Conversation.application_id, Conversation.id).where(Conversation.application_id.in_(application_ids))
    )
    return dict(rows.all())


def _application_fields(app: Application) -> dict:
    return dict(
        id=app.id,
        job_id=app.job_id,
        job_title=app.job.title,
        company=company_name(app.job.client),
        job_status=app.job.status,
        freelancer_id=app.freelancer_id,
        freelancer_name=app.freelancer.full_name,
        status=app.status,
        cover_letter=app.cover_letter,
        tokens_spent=app.tokens_spent,
        created_at=app.created_at,
        updated_at=app.updated_at,
    )


async def applications_to_out(db: AsyncSession, apps: list[Application]) -> list[ApplicationOut]:
    conv = await _conversation_ids(db, [a.id for a in apps])
    return [ApplicationOut(**_application_fields(a), conversation_id=conv.get(a.id)) for a in apps]


async def applicants_to_out(db: AsyncSession, apps: list[Application]) -> list[ApplicantOut]:
    conv = await _conversation_ids(db, [a.id for a in apps])
    return [
        ApplicantOut(**_application_fields(a), conversation_id=conv.get(a.id), freelancer=to_public_user(a.freelancer))
        for a in apps
    ]
