import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models import Activity, User
from app.schemas.user import ProfileUpdateIn, PublicUserOut, UserOut
from app.services.auth import load_user
from app.services.users import ensure_profile, get_or_create_skills, to_public_user, to_user_out

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me/profile", response_model=UserOut)
async def get_my_profile(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return to_user_out(await load_user(db, user.id))


@router.put("/me/profile", response_model=UserOut)
async def update_my_profile(
    data: ProfileUpdateIn,
    current: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = await load_user(db, current.id)
    ensure_profile(user)
    changes = data.model_dump(exclude_unset=True)

    if "full_name" in changes and changes["full_name"]:
        user.full_name = " ".join(changes["full_name"].split())

    if user.role == "freelancer":
        profile = user.freelancer_profile
        for field in ("title", "location", "hourly_rate", "bio"):
            if field in changes:
                setattr(profile, field, changes[field] if changes[field] is not None else
                        (None if field == "hourly_rate" else ""))
        if "skills" in changes and changes["skills"] is not None:
            user.skills = await get_or_create_skills(db, changes["skills"])
    elif user.role == "client":
        profile = user.client_profile
        for field in ("company_name", "location", "bio"):
            if field in changes:
                setattr(profile, field, changes[field] or "")

    db.add(Activity(user_id=user.id, type="profile", title="Profile updated",
                    description="Your profile information has been updated."))
    await db.commit()
    return to_user_out(await load_user(db, user.id))


@router.get("/{user_id}", response_model=PublicUserOut)
async def get_public_profile(
    user_id: uuid.UUID,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = await load_user(db, user_id)
    if user is None or user.role == "admin":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found.")
    return to_public_user(user)
