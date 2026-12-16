import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token, create_refresh_jwt, decode_token, hash_password, refresh_expiry, verify_password,
)
from app.models import Activity, ClientProfile, FreelancerProfile, Notification, RefreshToken, TokenTransaction, User
from app.schemas.user import RegisterIn


async def load_user(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    stmt = select(User).where(User.id == user_id).execution_options(populate_existing=True)
    return (await db.scalars(stmt)).first()


async def register_user(db: AsyncSession, data: RegisterIn) -> User:
    email = data.email.lower()
    if await db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")

    user = User(
        email=email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        role=data.role,
        token_balance=settings.welcome_bonus,
    )
    if data.role == "freelancer":
        user.freelancer_profile = FreelancerProfile()
    else:
        user.client_profile = ClientProfile()
    db.add(user)
    await db.flush()

    db.add_all([
        TokenTransaction(user_id=user.id, type="bonus", amount=settings.welcome_bonus, description="Welcome bonus"),
        Notification(
            user_id=user.id,
            title="Welcome to SkillLink!",
            message="Complete your profile to get better results. Ask the AI assistant if you need help.",
            link="/profile" if data.role == "freelancer" else "/settings",
        ),
        Activity(user_id=user.id, type="account", title="Account created",
                 description=f"You joined SkillLink as a {data.role}."),
    ])
    await db.commit()
    return await load_user(db, user.id)


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = (await db.scalars(select(User).where(User.email == email.lower()))).first()
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account has been suspended. Contact support.")
    return user


async def issue_tokens(db: AsyncSession, user: User, persistent: bool = True) -> tuple[str, str]:
    """Returns (access_token, refresh_token) and stores the refresh token id."""
    expires_at = refresh_expiry()
    record = RefreshToken(user_id=user.id, expires_at=expires_at, persistent=persistent)
    db.add(record)
    await db.flush()
    refresh = create_refresh_jwt(record.id, user.id, expires_at)
    access = create_access_token(user.id, user.role)
    await db.commit()
    return access, refresh


async def rotate_refresh_token(db: AsyncSession, token: str | None) -> tuple[User, str, str, bool]:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired. Please log in again.")
    payload = decode_token(token, "refresh") if token else None
    if not payload:
        raise unauthorized
    try:
        token_id = uuid.UUID(payload["jti"])
    except (KeyError, ValueError):
        raise unauthorized from None

    # Revoke atomically so the same refresh token can only be used once.
    revoked = await db.execute(
        update(RefreshToken)
        .where(RefreshToken.id == token_id, RefreshToken.revoked_at.is_(None),
               RefreshToken.expires_at > datetime.now(UTC))
        .values(revoked_at=datetime.now(UTC))
        .returning(RefreshToken.user_id, RefreshToken.persistent)
    )
    row = revoked.first()
    if row is None:
        await db.rollback()
        raise unauthorized
    user_id, persistent = row

    user = await load_user(db, user_id)
    if user is None or not user.is_active:
        await db.commit()
        raise unauthorized

    access, refresh = await issue_tokens(db, user, persistent)
    return user, access, refresh, persistent


async def revoke_refresh_token(db: AsyncSession, token: str | None) -> None:
    payload = decode_token(token, "refresh") if token else None
    if not payload:
        return
    try:
        token_id = uuid.UUID(payload["jti"])
    except (KeyError, ValueError):
        return
    await db.execute(
        update(RefreshToken).where(RefreshToken.id == token_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await db.commit()


async def revoke_all_refresh_tokens(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(
        update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
