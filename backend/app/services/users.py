from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ClientProfile, FreelancerProfile, Skill, User
from app.schemas.user import PublicUserOut, UserOut


def profile_completion(user: User) -> int:
    if user.role == "freelancer":
        p = user.freelancer_profile
        checks = [
            bool(user.full_name),
            bool(p and p.title),
            bool(p and p.location),
            bool(p and p.hourly_rate),
            bool(p and len(p.bio or "") >= 30),
            len(user.skills) >= 3,
        ]
    elif user.role == "client":
        p = user.client_profile
        checks = [bool(user.full_name), bool(p and p.company_name), bool(p and p.location), bool(p and p.bio)]
    else:
        return 100
    return round(100 * sum(checks) / len(checks))


def _profile_fields(user: User) -> dict:
    fields: dict = {"skills": [s.name for s in user.skills]}
    if user.freelancer_profile:
        p = user.freelancer_profile
        fields.update(title=p.title, location=p.location, hourly_rate=p.hourly_rate, bio=p.bio)
    if user.client_profile:
        p = user.client_profile
        fields.update(company_name=p.company_name, location=p.location, bio=p.bio)
    return fields


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        token_balance=user.token_balance,
        avatar=user.initials,
        created_at=user.created_at,
        profile_completion=profile_completion(user),
        **_profile_fields(user),
    )


def to_public_user(user: User) -> PublicUserOut:
    return PublicUserOut(
        id=user.id,
        full_name=user.full_name,
        role=user.role,
        avatar=user.initials,
        member_since=user.created_at,
        **_profile_fields(user),
    )


async def get_or_create_skills(db: AsyncSession, names: list[str]) -> list[Skill]:
    if not names:
        return []
    lowered = [n.lower() for n in names]
    existing = (await db.scalars(select(Skill).where(func.lower(Skill.name).in_(lowered)))).all()
    by_lower = {s.name.lower(): s for s in existing}
    result = []
    for name in names:
        skill = by_lower.get(name.lower())
        if skill is None:
            skill = Skill(name=name)
            db.add(skill)
            by_lower[name.lower()] = skill
        result.append(skill)
    await db.flush()
    return result


def ensure_profile(user: User) -> None:
    if user.role == "freelancer" and user.freelancer_profile is None:
        user.freelancer_profile = FreelancerProfile()
    elif user.role == "client" and user.client_profile is None:
        user.client_profile = ClientProfile()
