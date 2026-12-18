from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import ratelimit
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import hash_password_async, verify_password_async
from app.db.session import get_db
from app.models import User
from app.schemas.common import Message
from app.schemas.user import ChangePasswordIn, LoginIn, PasswordChangedOut, RegisterIn, TokenOut, UserOut
from app.services import auth as auth_service
from app.services.realtime import manager
from app.services.users import to_user_out

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_PATH = "/api/auth"


def _set_refresh_cookie(response: Response, token: str, persistent: bool = True) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_days * 24 * 3600 if persistent else None,
        path=COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(settings.refresh_cookie_name, path=COOKIE_PATH, httponly=True,
                           secure=settings.cookie_secure, samesite=settings.cookie_samesite)


def _address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _too_many(detail: str, minutes: int) -> HTTPException:
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail, headers={"Retry-After": str(minutes * 60)})


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
async def register(data: RegisterIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    if not ratelimit.registrations.allow(_address(request)):
        raise _too_many("Too many new accounts from this network. Please try again later.", 60)
    user = await auth_service.register_user(db, data)
    access, refresh = await auth_service.issue_tokens(db, user)
    _set_refresh_cookie(response, refresh)
    return TokenOut(access_token=access, user=to_user_out(user))


@router.post("/login", response_model=TokenOut)
async def login(data: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    address = _address(request)
    account = f"{address}|{data.email.lower()}"
    if not ratelimit.login_by_account.allow(account) or not ratelimit.login_by_address.allow(address):
        raise _too_many("Too many login attempts. Please wait 15 minutes and try again.", 15)
    user = await auth_service.authenticate(db, data.email, data.password)
    ratelimit.login_by_account.forget(account)
    ratelimit.login_by_address.undo(address)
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
    except HTTPException as exc:
        if await auth_service.was_just_used(db, refresh_token):
            raise
        # Headers set on `response` are lost when an error is raised, so send the cookie removal with it.
        expired = Response()
        _clear_refresh_cookie(expired)
        raise HTTPException(exc.status_code, exc.detail, headers={"Set-Cookie": expired.headers["set-cookie"]}) from None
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


@router.post("/change-password", response_model=PasswordChangedOut)
async def change_password(
    data: ChangePasswordIn,
    response: Response,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    refresh_token: str | None = Cookie(default=None, alias=settings.refresh_cookie_name),
):
    attempts = f"password|{user.id}"
    if not ratelimit.login_by_account.allow(attempts):
        raise _too_many("Too many attempts. Please wait 15 minutes and try again.", 15)
    if not await verify_password_async(data.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Current password is incorrect.")
    ratelimit.login_by_account.forget(attempts)
    if data.current_password == data.new_password:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "New password must be different from the current one.")
    persistent = await auth_service.is_persistent_session(db, refresh_token)
    user.password_hash = await hash_password_async(data.new_password)
    await auth_service.end_all_sessions(db, user)
    # This browser stays logged in with a new session; every other one is logged out.
    access, new_refresh = await auth_service.issue_tokens(db, user, persistent)
    _set_refresh_cookie(response, new_refresh, persistent)
    background.add_task(manager.close_user, user.id)
    return PasswordChangedOut(message="Password changed. Your other devices were logged out.", access_token=access)
