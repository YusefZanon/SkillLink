"""Startup tasks: ensure the admin account exists and load demo data (idempotent)."""
import asyncio
import logging

from sqlalchemy import select

from app.core.config import PUBLIC_PASSWORDS, settings
from app.core.security import hash_password, verify_password
from app.db.session import SessionLocal, engine
from app.models import User
from app.services.auth import end_all_sessions, purge_expired_refresh_tokens

log = logging.getLogger("bootstrap")


async def ensure_admin() -> None:
    async with SessionLocal() as db:
        email = settings.admin_email.lower()
        admin = await db.scalar(select(User).where(User.email == email))
        if admin is not None:
            # Older installations may have created this account with a published password.
            if any(verify_password(password, admin.password_hash) for password in PUBLIC_PASSWORDS):
                admin.password_hash = hash_password(settings.admin_password)
                await end_all_sessions(db, admin)
                await db.commit()
                log.warning("Admin account %s still used a published password; replaced it with ADMIN_PASSWORD", email)
            return
        db.add(User(email=email, password_hash=hash_password(settings.admin_password),
                    full_name="SkillLink Admin", role="admin", token_balance=0))
        await db.commit()
        log.info("Created admin account %s", email)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    await ensure_admin()
    async with SessionLocal() as db:
        await purge_expired_refresh_tokens(db)
    if settings.seed_demo_data:
        from seed.demo import seed_demo

        async with SessionLocal() as db:
            await seed_demo(db)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
