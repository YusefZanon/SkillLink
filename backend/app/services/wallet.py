"""Token balance changes. Every change is written to the ledger in the same transaction."""
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import TokenTransaction, User

NOT_ENOUGH_TOKENS = "Not enough tokens. Visit the Token Store."


async def lock_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    """Row-locks the user so concurrent token changes are serialized."""
    stmt = select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True)
    return (await db.scalars(stmt)).one()


async def change_tokens(
    db: AsyncSession, user: User, amount: int, type_: str, description: str, reference_id: uuid.UUID | None = None
) -> None:
    """Applies a token change to an already-locked user and records it in the ledger."""
    if user.token_balance + amount < 0:
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, NOT_ENOUGH_TOKENS)
    user.token_balance += amount
    db.add(TokenTransaction(user_id=user.id, type=type_, amount=amount, description=description,
                            reference_id=reference_id))
