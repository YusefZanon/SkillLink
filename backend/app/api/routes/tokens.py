import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import TOKEN_PACKAGES
from app.core.deps import get_current_user
from app.db.session import get_db
from app.models import TokenTransaction, User
from app.schemas.common import CamelModel, Page
from app.services.applications import change_tokens, lock_user
from app.services.events import commit_and_push, notify, record_activity

router = APIRouter(prefix="/tokens", tags=["tokens"])


class BalanceOut(CamelModel):
    balance: int
    total_spent: int
    total_received: int


class TransactionOut(CamelModel):
    id: uuid.UUID
    type: str
    amount: int
    description: str
    created_at: datetime


class PackageOut(CamelModel):
    id: str
    name: str
    tokens: int
    price_usd: int


class PurchaseIn(CamelModel):
    package_id: str


class PurchaseOut(CamelModel):
    balance: int
    added: int
    message: str


@router.get("/balance", response_model=BalanceOut)
async def balance(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    spent = await db.scalar(
        select(func.coalesce(func.sum(TokenTransaction.amount), 0))
        .where(TokenTransaction.user_id == user.id, TokenTransaction.amount < 0)
    )
    received = await db.scalar(
        select(func.coalesce(func.sum(TokenTransaction.amount), 0))
        .where(TokenTransaction.user_id == user.id, TokenTransaction.amount > 0)
    )
    return BalanceOut(balance=user.token_balance, total_spent=-spent, total_received=received)


@router.get("/transactions", response_model=Page[TransactionOut])
async def transactions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(select(func.count()).select_from(TokenTransaction).where(TokenTransaction.user_id == user.id))
    rows = (await db.scalars(
        select(TokenTransaction).where(TokenTransaction.user_id == user.id)
        .order_by(TokenTransaction.created_at.desc(), TokenTransaction.id)
        .offset((page - 1) * page_size).limit(page_size)
    )).all()
    return Page(items=[TransactionOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/packages", response_model=list[PackageOut])
async def packages():
    return TOKEN_PACKAGES


@router.post("/purchase", response_model=PurchaseOut)
async def purchase(data: PurchaseIn, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    package = next((p for p in TOKEN_PACKAGES if p["id"] == data.package_id), None)
    if package is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Token package not found.")
    locked = await lock_user(db, user.id)
    await change_tokens(db, locked, package["tokens"], "purchase", f"Demo purchase: {package['name']} package")
    record_activity(db, locked.id, "tokens", "Tokens added",
                    f"{package['tokens']} demo tokens were added to your wallet.")
    notify(db, locked.id, "Tokens added", f"{package['tokens']} tokens were added to your wallet (demo).", "/tokens")
    await commit_and_push(db)
    return PurchaseOut(balance=locked.token_balance, added=package["tokens"],
                       message=f"{package['tokens']} demo tokens added successfully.")
