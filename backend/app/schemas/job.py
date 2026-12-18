import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.schemas.common import CamelModel, strip_text
from app.schemas.user import PublicUserOut

WorkType = Literal["Remote", "Hybrid", "Onsite"]
PaymentType = Literal["fixed", "hourly"]
Experience = Literal["Entry Level", "Intermediate", "Expert"]

CATEGORIES = [
    "Web Development", "Mobile Development", "UI/UX Design", "Graphic Design",
    "Writing & Translation", "Digital Marketing", "Data & AI", "Video & Animation", "Other",
]


def _clean_skills(value: list[str] | None) -> list[str] | None:
    if value is None:
        return None
    seen: dict[str, str] = {}
    for raw in value:
        name = " ".join(raw.split())[:60]
        if name and name.lower() not in seen:
            seen[name.lower()] = name
    return list(seen.values())


def _not_past(value: date | None) -> date | None:
    if value is not None and value < date.today():
        raise ValueError("Deadline cannot be in the past.")
    return value


class JobIn(CamelModel):
    title: str = Field(min_length=5, max_length=160)
    description: str = Field(min_length=20, max_length=5000)
    category: str = Field(max_length=80)
    work_type: WorkType = "Remote"
    budget_min: int = Field(ge=0, le=1_000_000)
    budget_max: int = Field(ge=1, le=1_000_000)
    payment_type: PaymentType = "fixed"
    experience_level: Experience = "Intermediate"
    skills: list[str] = Field(default_factory=list, max_length=15)
    deadline: date | None = None

    _strip = field_validator("title", "description", mode="before")(strip_text)

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, value: list[str] | None) -> list[str] | None:
        return _clean_skills(value)

    @field_validator("category")
    @classmethod
    def category_known(cls, value: str) -> str:
        if value not in CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(CATEGORIES)}")
        return value

    @field_validator("deadline")
    @classmethod
    def deadline_future(cls, value: date | None) -> date | None:
        return _not_past(value)

    @model_validator(mode="after")
    def budget_order(self):
        if self.budget_max < self.budget_min:
            raise ValueError("Maximum budget must be greater than or equal to the minimum budget.")
        return self


class JobUpdateIn(CamelModel):
    title: str | None = Field(default=None, min_length=5, max_length=160)
    description: str | None = Field(default=None, min_length=20, max_length=5000)
    category: str | None = None
    work_type: WorkType | None = None
    budget_min: int | None = Field(default=None, ge=0, le=1_000_000)
    budget_max: int | None = Field(default=None, ge=1, le=1_000_000)
    payment_type: PaymentType | None = None
    experience_level: Experience | None = None
    skills: list[str] | None = Field(default=None, max_length=15)
    deadline: date | None = None

    _strip = field_validator("title", "description", mode="before")(strip_text)

    @field_validator("deadline")
    @classmethod
    def deadline_future(cls, value: date | None) -> date | None:
        return _not_past(value)

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, value: list[str] | None) -> list[str] | None:
        return _clean_skills(value)

    @field_validator("category")
    @classmethod
    def category_known(cls, value: str | None) -> str | None:
        if value is not None and value not in CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(CATEGORIES)}")
        return value


class JobOut(CamelModel):
    id: uuid.UUID
    client_id: uuid.UUID
    title: str
    description: str
    category: str
    work_type: str
    budget_min: int
    budget_max: int
    budget_label: str
    payment_type: str
    experience_level: str
    tokens_required: int
    status: str
    featured: bool
    deadline: date | None
    created_at: datetime
    skills: list[str]
    company: str
    client_name: str
    client_verified: bool = False
    # False once the job is taken, closed, past its deadline, or its client is suspended.
    accepts_applications: bool = False
    # Only filled for the job's owner and administrators.
    review_note: str = ""
    applicants_count: int = 0
    is_saved: bool = False
    my_application_status: str | None = None


class ApplyIn(CamelModel):
    cover_letter: str = Field(default="", max_length=5000)


class ApplicationOut(CamelModel):
    id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    company: str
    job_status: str
    freelancer_id: uuid.UUID
    freelancer_name: str
    status: str
    cover_letter: str
    tokens_spent: int
    created_at: datetime
    updated_at: datetime
    conversation_id: uuid.UUID | None = None


class ApplicantOut(ApplicationOut):
    freelancer: PublicUserOut


class ApplicationStatusIn(CamelModel):
    status: Literal["shortlisted", "accepted", "rejected"]
