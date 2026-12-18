import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer,
    String, Table, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import Skill, User

# pending: waiting for an administrator; rejected: not approved.
JOB_STATUSES = ("pending", "open", "in_progress", "completed", "closed", "rejected")
WORK_TYPES = ("Remote", "Hybrid", "Onsite")
PAYMENT_TYPES = ("fixed", "hourly")
EXPERIENCE_LEVELS = ("Entry Level", "Intermediate", "Expert")
# cancelled: the client accepted someone else.
APPLICATION_STATUSES = ("under_review", "shortlisted", "accepted", "rejected", "withdrawn", "cancelled")

job_skills = Table(
    "job_skills",
    Base.metadata,
    Column("job_id", UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", Integer, ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
)


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("status IN ('pending','open','in_progress','completed','closed','rejected')",
                        name="status_valid"),
        CheckConstraint("work_type IN ('Remote','Hybrid','Onsite')", name="work_type_valid"),
        CheckConstraint("payment_type IN ('fixed','hourly')", name="payment_type_valid"),
        CheckConstraint("budget_min >= 0 AND budget_max >= budget_min", name="budget_valid"),
        Index("ix_jobs_status_created", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(80), index=True)
    work_type: Mapped[str] = mapped_column(String(20), default="Remote")
    budget_min: Mapped[int] = mapped_column(Integer)
    budget_max: Mapped[int] = mapped_column(Integer)
    payment_type: Mapped[str] = mapped_column(String(20), default="fixed")
    experience_level: Mapped[str] = mapped_column(String(30), default="Intermediate")
    tokens_required: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    # Why an administrator did not approve the job.
    review_note: Mapped[str] = mapped_column(Text, default="", server_default="")
    featured: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    deadline: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    client: Mapped[User] = relationship(lazy="selectin")
    skills: Mapped[list[Skill]] = relationship(secondary=job_skills, lazy="selectin", order_by=Skill.name)


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("job_id", "freelancer_id", name="uq_applications_job_freelancer"),
        CheckConstraint(
            "status IN ('under_review','shortlisted','accepted','rejected','withdrawn','cancelled')",
            name="status_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), index=True
    )
    freelancer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    cover_letter: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(String(20), default="under_review", server_default="under_review")
    tokens_spent: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    job: Mapped[Job] = relationship(lazy="selectin")
    freelancer: Mapped[User] = relationship(lazy="selectin")


class SavedJob(Base):
    __tablename__ = "saved_jobs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
