"""Startup tasks: ensure the admin account exists and load demo data (idempotent)."""
import asyncio
import logging

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models import User

log = logging.getLogger("bootstrap")


async def ensure_admin() -> None:
    async with SessionLocal() as db:
        email = settings.admin_email.lower()
        if await db.scalar(select(User.id).where(User.email == email)):
            return
        db.add(User(email=email, password_hash=hash_password(settings.admin_password),
                    full_name="SkillLink Admin", role="admin", token_balance=0))
        await db.commit()
        log.info("Created admin account %s", email)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    await ensure_admin()
    if settings.seed_demo_data:
        from seed.demo import seed_demo

        async with SessionLocal() as db:
            await seed_demo(db)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
