from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.models import User
from app.schemas.common import Message
from app.schemas.user import ChangePasswordIn, LoginIn, RegisterIn, TokenOut, UserOut
from app.services import auth as auth_service
from app.services.users import to_user_out

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_PATH = "/api/auth"


def _set_refresh_cookie(response: Response, token: str, persistent: bool = True) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_days * 24 * 3600 if persistent else None,
        path=COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(settings.refresh_cookie_name, path=COOKIE_PATH)


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterIn, response: Response, db: AsyncSession = Depends(get_db)):
    user = await auth_service.register_user(db, data)
    access, refresh = await auth_service.issue_tokens(db, user)
    _set_refresh_cookie(response, refresh)
    return TokenOut(access_token=access, user=to_user_out(user))


@router.post("/login", response_model=TokenOut)
async def login(data: LoginIn, response: Response, db: AsyncSession = Depends(get_db)):
    user = await auth_service.authenticate(db, data.email, data.password)
    access, refresh = await auth_service.issue_tokens(db, user, data.remember_me)
    _set_refresh_cookie(response, refresh, data.remember_me)
    user = await auth_service.load_user(db, user.id)
    return TokenOut(access_token=access, user=to_user_out(user))


@router.post("/refresh", response_model=TokenOut)
async def refresh(
    response: Response,
    db: AsyncSession = Depends(get_db),
    refresh_token: str | None = Cookie(default=None, alias=settings.refresh_cookie_name),
):
    try:
        user, access, new_refresh, persistent = await auth_service.rotate_refresh_token(db, refresh_token)
    except HTTPException:
        _clear_refresh_cookie(response)
        raise
    _set_refresh_cookie(response, new_refresh, persistent)
    return TokenOut(access_token=access, user=to_user_out(user))


@router.post("/logout", response_model=Message)
async def logout(
    response: Response,
    db: AsyncSession = Depends(get_db),
    refresh_token: str | None = Cookie(default=None, alias=settings.refresh_cookie_name),
):
    await auth_service.revoke_refresh_token(db, refresh_token)
    _clear_refresh_cookie(response)
    return Message(message="Logged out.")


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return to_user_out(await auth_service.load_user(db, user.id))


@router.post("/change-password", response_model=Message)
async def change_password(
    data: ChangePasswordIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect.")
    if data.current_password == data.new_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "New password must be different from the current one.")
    user.password_hash = hash_password(data.new_password)
    await db.commit()
    return Message(message="Password changed successfully.")
