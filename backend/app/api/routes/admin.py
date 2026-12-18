import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_admin
from app.db.session import get_db
from app.models import AiChatMessage, Application, Job, KbChunk, KbDocument, Message, User
from app.schemas.common import CamelModel, Page, strip_text
from app.schemas.job import JobOut
from app.services import kb_indexing, llm
from app.services.applications import close_job
from app.services.auth import end_all_sessions
from app.services.events import commit_and_push, notify, record_activity
from app.services.jobs import get_job_or_404, job_to_out, jobs_to_out
from app.services.realtime import manager

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class StatsOut(CamelModel):
    users: dict[str, int]
    suspended_users: int
    jobs: dict[str, int]
    applications: dict[str, int]
    messages: int
    assistant_questions: int
    kb_documents: int
    kb_chunks: int


class AdminUserOut(CamelModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    is_verified: bool
    token_balance: int
    created_at: datetime
    last_seen_at: datetime | None


class UserStatusIn(CamelModel):
    is_active: bool | None = None
    is_verified: bool | None = None


class JobReviewIn(CamelModel):
    reason: str = Field(min_length=5, max_length=500)

    _strip = field_validator("reason", mode="before")(strip_text)


class KbDocumentOut(CamelModel):
    id: uuid.UUID
    slug: str
    language: str
    title: str
    source: str
    chunks: int
    indexed: bool
    updated_at: datetime


class KbDocumentDetail(KbDocumentOut):
    content: str


class KbDocumentIn(CamelModel):
    """Either raw markdown with front matter (`markdown`), or explicit fields."""
    markdown: str | None = Field(default=None, max_length=200_000)
    slug: str | None = None
    language: Literal["en", "ar"] | None = None
    title: str | None = Field(default=None, max_length=200)
    content: str | None = Field(default=None, max_length=200_000)


class ReindexOut(CamelModel):
    documents_indexed: int
    chunks: int


async def _count_by(db: AsyncSession, column) -> dict[str, int]:
    rows = (await db.execute(select(column, func.count()).group_by(column))).all()
    return {str(k): v for k, v in rows}


@router.get("/stats", response_model=StatsOut)
async def stats(db: AsyncSession = Depends(get_db)):
    return StatsOut(
        users=await _count_by(db, User.role),
        suspended_users=await db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(False))),
        jobs=await _count_by(db, Job.status),
        applications=await _count_by(db, Application.status),
        messages=await db.scalar(select(func.count()).select_from(Message)),
        assistant_questions=await db.scalar(
            select(func.count()).select_from(AiChatMessage).where(AiChatMessage.role == "user")),
        kb_documents=await db.scalar(select(func.count()).select_from(KbDocument)),
        kb_chunks=await db.scalar(select(func.count()).select_from(KbChunk)),
    )


@router.get("/users", response_model=Page[AdminUserOut])
async def list_users(
    q: str | None = Query(default=None, max_length=100),
    role: Literal["freelancer", "client", "admin"] | None = None,
    is_active: bool | None = Query(default=None, alias="isActive"),
    is_verified: bool | None = Query(default=None, alias="isVerified"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    db: AsyncSession = Depends(get_db),
):
    conditions = []
    if q:
        pattern = f"%{q.strip()}%"
        conditions.append(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
    if role:
        conditions.append(User.role == role)
    if is_active is not None:
        conditions.append(User.is_active.is_(is_active))
    if is_verified is not None:
        conditions.append(User.is_verified.is_(is_verified))
    total = await db.scalar(select(func.count()).select_from(User).where(*conditions))
    rows = (await db.scalars(
        select(User).where(*conditions).order_by(User.created_at.desc(), User.id)
        .offset((page - 1) * page_size).limit(page_size)
    )).all()
    return Page(items=[AdminUserOut.model_validate(u) for u in rows], total=total, page=page, page_size=page_size)


@router.patch("/users/{user_id}", response_model=AdminUserOut)
async def set_user_status(user_id: uuid.UUID, data: UserStatusIn, admin: User = Depends(require_admin),
                          db: AsyncSession = Depends(get_db)):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    if user.id == admin.id and data.is_active is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot suspend your own account.")
    if data.is_verified is not None and user.role == "admin":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only freelancers and clients can be verified.")

    if data.is_verified is not None and data.is_verified != user.is_verified:
        user.is_verified = data.is_verified
        if data.is_verified:
            notify(db, user.id, "Your account is verified",
                   "The SkillLink team verified your account. Other users now see a Verified badge next to your name.",
                   "/profile" if user.role == "freelancer" else "/settings")
    if data.is_active is not None:
        user.is_active = data.is_active
        if not data.is_active:
            await end_all_sessions(db, user)
    await commit_and_push(db)
    if data.is_active is False:
        await manager.close_user(user.id)
    return AdminUserOut.model_validate(user)


# ---- Job approval ----

@router.get("/jobs", response_model=Page[JobOut])
async def list_jobs(
    job_status: Literal["pending", "open", "in_progress", "completed", "closed", "rejected"] = Query(
        default="pending", alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Jobs waiting for approval come oldest first, so nobody waits longer than needed."""
    total = await db.scalar(select(func.count()).select_from(Job).where(Job.status == job_status))
    order = Job.created_at.asc() if job_status == "pending" else Job.created_at.desc()
    jobs = (await db.scalars(
        select(Job).where(Job.status == job_status).order_by(order, Job.id)
        .offset((page - 1) * page_size).limit(page_size)
    )).all()
    return Page(items=await jobs_to_out(db, list(jobs), admin), total=total, page=page, page_size=page_size)


async def _waiting_job(db: AsyncSession, job_id: uuid.UUID) -> Job:
    job = await get_job_or_404(db, job_id, lock=True)
    if job.status != "pending":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This job is not waiting for approval.")
    return job


@router.post("/jobs/{job_id}/approve", response_model=JobOut)
async def approve_job(job_id: uuid.UUID, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    job = await _waiting_job(db, job_id)
    job.status = "open"
    job.review_note = ""
    notify(db, job.client_id, "Project approved",
           f"\"{job.title}\" is now open and visible to freelancers.", "/client-dashboard")
    record_activity(db, job.client_id, "published", "Project published", job.title)
    await commit_and_push(db)
    return await job_to_out(db, await get_job_or_404(db, job.id), admin)


@router.post("/jobs/{job_id}/reject", response_model=JobOut)
async def reject_job(job_id: uuid.UUID, data: JobReviewIn, admin: User = Depends(require_admin),
                     db: AsyncSession = Depends(get_db)):
    job = await _waiting_job(db, job_id)
    # An edited job can already have applicants; they get their tokens back.
    await close_job(db, job, "rejected", "not approved by the SkillLink team")
    job.review_note = data.reason
    notify(db, job.client_id, "Project not approved",
           f"\"{job.title}\" was not approved: {data.reason} You can edit it and send it again.", "/client-dashboard")
    await commit_and_push(db)
    return await job_to_out(db, await get_job_or_404(db, job.id), admin)


# ---- Knowledge base ----

async def _doc_out(db: AsyncSession, documents: list[KbDocument], detail: bool = False) -> list:
    counts = dict((await db.execute(
        select(KbChunk.document_id, func.count()).group_by(KbChunk.document_id)
    )).all())
    cls = KbDocumentDetail if detail else KbDocumentOut
    return [
        cls(id=d.id, slug=d.slug, language=d.language, title=d.title, source=d.source,
            chunks=counts.get(d.id, 0), indexed=d.indexed_hash == d.content_hash, updated_at=d.updated_at,
            **({"content": d.content} if detail else {}))
        for d in documents
    ]


def _parse_input(data: KbDocumentIn, slug: str | None = None, language: str | None = None):
    """Fixed slug/language (when editing) win over anything in the request."""
    try:
        if data.markdown:
            text = data.markdown
        elif data.content and data.title:
            text = f"# {data.title.strip()}\n\n{data.content}"
        else:
            raise kb_indexing.KbFormatError("Provide a markdown file, or a title and content.")
        parsed = kb_indexing.parse_document(text, language or data.language, slug or data.slug)
    except kb_indexing.KbFormatError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    if (slug and parsed.slug != slug) or (language and parsed.language != language):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Slug and language cannot be changed.")
    return parsed


async def _index_or_502(db: AsyncSession, document: KbDocument) -> None:
    try:
        await kb_indexing.index_document(db, document)
    except llm.LLMError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            f"Saved, but indexing failed (embedding model unavailable): {exc}") from exc


@router.get("/kb/documents", response_model=list[KbDocumentOut])
async def list_documents(db: AsyncSession = Depends(get_db)):
    documents = (await db.scalars(select(KbDocument).order_by(KbDocument.slug, KbDocument.language))).all()
    return await _doc_out(db, list(documents))


@router.get("/kb/documents/{document_id}", response_model=KbDocumentDetail)
async def get_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    document = await db.get(KbDocument, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    return (await _doc_out(db, [document], detail=True))[0]


@router.post("/kb/documents", response_model=KbDocumentDetail, status_code=status.HTTP_201_CREATED)
async def create_document(data: KbDocumentIn, db: AsyncSession = Depends(get_db)):
    parsed = _parse_input(data)
    document = KbDocument(slug=parsed.slug, language=parsed.language, title=parsed.title, content=parsed.body,
                          content_hash=kb_indexing.content_hash(parsed.title + "\n" + parsed.body), source="admin")
    db.add(document)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT,
                            "A document with this slug and language already exists. Edit it instead.") from None
    await _index_or_502(db, document)
    return (await _doc_out(db, [document], detail=True))[0]


@router.put("/kb/documents/{document_id}", response_model=KbDocumentDetail)
async def update_document(document_id: uuid.UUID, data: KbDocumentIn, db: AsyncSession = Depends(get_db)):
    document = await db.get(KbDocument, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    parsed = _parse_input(data, document.slug, document.language)
    digest = kb_indexing.content_hash(parsed.title + "\n" + parsed.body)
    document.title, document.content, document.content_hash = parsed.title, parsed.body, digest
    document.source = "admin"
    await db.commit()
    if document.indexed_hash != digest:
        await _index_or_502(db, document)
    return (await _doc_out(db, [document], detail=True))[0]


@router.delete("/kb/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    document = await db.get(KbDocument, document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found.")
    on_disk = {(d.slug, d.language) for _, d in kb_indexing.read_kb_files()}
    if (document.slug, document.language) in on_disk:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Built-in guide pages can be edited but not deleted.")
    await db.delete(document)
    await db.commit()


@router.post("/kb/reindex", response_model=ReindexOut)
async def reindex(force: bool = False, db: AsyncSession = Depends(get_db)):
    try:
        await kb_indexing.sync_files(db)
        return ReindexOut(**await kb_indexing.index_pending(db, force=force))
    except llm.LLMError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Indexing failed: {exc}") from exc
