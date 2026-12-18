"""Applying, withdrawing and choosing applicants.

Rows are always locked in the same order (job, applications, users) so requests cannot deadlock.
"""
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Job, User
from app.services.events import commit_and_push, notify, record_activity
from app.services.jobs import why_not_accepting
from app.services.wallet import NOT_ENOUGH_TOKENS, change_tokens, lock_user

# Allowed client-driven status changes.
CLIENT_TRANSITIONS = {
    "under_review": {"shortlisted", "accepted", "rejected"},
    "shortlisted": {"accepted", "rejected"},
}
WAITING = ("under_review", "shortlisted")


async def apply_to_job(db: AsyncSession, freelancer: User, job_id: uuid.UUID, cover_letter: str) -> Application:
    # A shared lock: many freelancers can apply at once, but the job cannot be closed or taken meanwhile.
    job = await db.get(Job, job_id, with_for_update={"read": True}, populate_existing=True)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found.")
    reason = why_not_accepting(job)
    if reason:
        await db.rollback()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, reason)

    user = await lock_user(db, freelancer.id)
    existing = await db.scalar(
        select(Application.id).where(Application.job_id == job_id, Application.freelancer_id == user.id)
    )
    if existing:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already applied to this job.")

    if user.token_balance < job.tokens_required:
        await db.rollback()
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, NOT_ENOUGH_TOKENS)

    application = Application(
        id=uuid.uuid4(), job_id=job.id, freelancer_id=user.id,
        cover_letter=cover_letter.strip(), tokens_spent=job.tokens_required,
    )
    db.add(application)
    await change_tokens(db, user, -job.tokens_required, "spent", f"Application: {job.title}", application.id)
    record_activity(db, user.id, "application", "Application submitted",
                    f"You applied for {job.title}.")
    notify(db, job.client_id, "New application",
           f"{user.full_name} applied to your job \"{job.title}\".", f"/client/jobs/{job.id}/applicants")
    notify(db, user.id, "Application submitted",
           f"Your application for {job.title} was submitted. {job.tokens_required} tokens were used.",
           "/applications")
    try:
        await commit_and_push(db)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already applied to this job.") from None
    return application


async def withdraw(db: AsyncSession, freelancer: User, application_id: uuid.UUID) -> Application:
    application = await db.get(Application, application_id, with_for_update=True, populate_existing=True)
    if application is None or application.freelancer_id != freelancer.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found.")
    if application.status != "under_review":
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "You can only withdraw an application while it is under review.")
    user = await lock_user(db, freelancer.id)
    application.status = "withdrawn"
    await change_tokens(db, user, application.tokens_spent, "refund",
                        f"Refund: withdrew from {application.job.title}", application.id)
    record_activity(db, user.id, "application", "Application withdrawn",
                    f"You withdrew your application for {application.job.title}. "
                    f"{application.tokens_spent} tokens were refunded.")
    notify(db, application.job.client_id, "Application withdrawn",
           f"{user.full_name} withdrew their application for \"{application.job.title}\".",
           f"/client/jobs/{application.job_id}/applicants")
    await commit_and_push(db)
    return application


STATUS_MESSAGES = {
    "shortlisted": ("You've been shortlisted", "Good news! You were shortlisted for {title}."),
    "accepted": ("Application accepted", "Congratulations! Your application for {title} was accepted."),
    "rejected": ("Application update", "Your application for {title} was not selected this time."),
    "cancelled": ("Application cancelled", "The client chose another freelancer for {title}."),
}


def _waiting_applications(job_id: uuid.UUID):
    return (
        select(Application).where(Application.job_id == job_id, Application.status.in_(WAITING))
        .order_by(Application.freelancer_id).with_for_update().execution_options(populate_existing=True)
    )


async def change_status(db: AsyncSession, client: User, application_id: uuid.UUID, new_status: str) -> Application:
    job_id = await db.scalar(select(Application.job_id).where(Application.id == application_id))
    if job_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found.")
    job = await db.get(Job, job_id, with_for_update=True, populate_existing=True)
    if job is None or job.client_id != client.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only manage applications to your own jobs.")
    application = await db.get(Application, application_id, with_for_update=True, populate_existing=True)

    allowed = CLIENT_TRANSITIONS.get(application.status, set())
    if new_status not in allowed:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Cannot change an application from {application.status} to {new_status}.")
    if new_status == "accepted" and job.status != "open":
        detail = ("This job is waiting for approval. You can accept a freelancer once it is open again."
                  if job.status == "pending" else "This job already has an accepted freelancer.")
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail)

    application.status = new_status
    title, message = STATUS_MESSAGES[new_status]
    notify(db, application.freelancer_id, title, message.format(title=job.title), "/applications")
    record_activity(db, client.id, "application", f"Application {new_status}",
                    f"{application.freelancer.full_name} — {job.title}")

    if new_status == "accepted":
        job.status = "in_progress"
        await db.flush()  # so the accepted application is not among the waiting ones
        title, message = STATUS_MESSAGES["cancelled"]
        for other in (await db.scalars(_waiting_applications(job.id))).all():
            other.status = "cancelled"  # like a rejection: the tokens are not refunded
            notify(db, other.freelancer_id, title, message.format(title=job.title), "/applications")
    await commit_and_push(db)
    return application


async def close_job(db: AsyncSession, job: Job, final_status: str, reason: str) -> int:
    """Ends a locked job and refunds the applicants that were still waiting. Returns how many."""
    pending = (await db.scalars(_waiting_applications(job.id))).all()
    for application in pending:
        user = await lock_user(db, application.freelancer_id)
        application.status = "rejected"
        await change_tokens(db, user, application.tokens_spent, "refund", f"Refund: {job.title}", application.id)
        notify(db, user.id, "Job closed",
               f"\"{job.title}\" was {reason}. Your {application.tokens_spent} tokens were refunded.",
               "/applications")
    job.status = final_status
    return len(pending)
