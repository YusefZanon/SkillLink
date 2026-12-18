from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_client, require_freelancer
from app.db.session import get_db
from app.models import Application, Job, SavedJob, User, job_skills, user_skills
from app.schemas.common import CamelModel
from app.schemas.job import JobOut
from app.services.jobs import jobs_to_out, open_job_conditions
from app.services.users import profile_completion

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class FreelancerStats(CamelModel):
    total_applications: int
    active_applications: int
    accepted_applications: int
    saved_jobs: int
    tokens: int
    profile_completion: int


class FreelancerDashboard(CamelModel):
    stats: FreelancerStats
    recommended_jobs: list[JobOut]


class ClientStats(CamelModel):
    total_projects: int
    waiting_projects: int
    open_projects: int
    in_progress_projects: int
    completed_projects: int
    total_proposals: int
    pending_proposals: int


@router.get("/freelancer", response_model=FreelancerDashboard)
async def freelancer_dashboard(user: User = Depends(require_freelancer), db: AsyncSession = Depends(get_db)):
    status_counts = dict((await db.execute(
        select(Application.status, func.count()).where(Application.freelancer_id == user.id)
        .group_by(Application.status)
    )).all())
    saved = await db.scalar(select(func.count()).select_from(SavedJob).where(SavedJob.user_id == user.id))

    # Open jobs ranked by how many of the freelancer's skills they need, newest first.
    match_count = (
        select(func.count())
        .select_from(job_skills)
        .join(user_skills, user_skills.c.skill_id == job_skills.c.skill_id)
        .where(job_skills.c.job_id == Job.id, user_skills.c.user_id == user.id)
        .correlate(Job)
        .scalar_subquery()
    )
    already_applied = select(Application.job_id).where(Application.freelancer_id == user.id)
    jobs = (await db.scalars(
        select(Job).where(*open_job_conditions(), Job.id.not_in(already_applied))
        .order_by(match_count.desc(), Job.featured.desc(), Job.created_at.desc()).limit(6)
    )).all()

    return FreelancerDashboard(
        stats=FreelancerStats(
            total_applications=sum(status_counts.values()),
            active_applications=status_counts.get("under_review", 0) + status_counts.get("shortlisted", 0),
            accepted_applications=status_counts.get("accepted", 0),
            saved_jobs=saved,
            tokens=user.token_balance,
            profile_completion=profile_completion(user),
        ),
        recommended_jobs=await jobs_to_out(db, list(jobs), user),
    )


@router.get("/client", response_model=ClientStats)
async def client_dashboard(user: User = Depends(require_client), db: AsyncSession = Depends(get_db)):
    status_counts = dict((await db.execute(
        select(Job.status, func.count()).where(Job.client_id == user.id).group_by(Job.status)
    )).all())
    proposal_counts = dict((await db.execute(
        select(Application.status, func.count())
        .join(Job, Job.id == Application.job_id)
        .where(Job.client_id == user.id, Application.status != "withdrawn")
        .group_by(Application.status)
    )).all())
    return ClientStats(
        total_projects=sum(status_counts.values()),
        waiting_projects=status_counts.get("pending", 0),
        open_projects=status_counts.get("open", 0),
        in_progress_projects=status_counts.get("in_progress", 0),
        completed_projects=status_counts.get("completed", 0),
        total_proposals=sum(proposal_counts.values()),
        pending_proposals=proposal_counts.get("under_review", 0) + proposal_counts.get("shortlisted", 0),
    )
