"""Step 2: database-level rules."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


async def _insert_user(conn, email: str, role: str = "freelancer", balance: int = 0) -> uuid.UUID:
    user_id = uuid.uuid4()
    await conn.execute(text(
        "INSERT INTO users (id, email, password_hash, full_name, role, token_balance) "
        "VALUES (:id, :email, 'x', 'Name', :role, :balance)"
    ), {"id": user_id, "email": email, "role": role, "balance": balance})
    return user_id


async def _insert_job(conn, client_id: uuid.UUID) -> uuid.UUID:
    job_id = uuid.uuid4()
    await conn.execute(text(
        "INSERT INTO jobs (id, client_id, title, description, category, work_type, budget_min, budget_max, "
        "payment_type, experience_level, tokens_required) "
        "VALUES (:id, :client, 'T', 'D', 'Web Development', 'Remote', 1, 2, 'fixed', 'Intermediate', 5)"
    ), {"id": job_id, "client": client_id})
    return job_id


async def test_expected_tables_exist(db_engine):
    async with db_engine.connect() as conn:
        tables = set((await conn.execute(text(
            "SELECT tablename FROM pg_tables WHERE schemaname='public'"
        ))).scalars().all())
    expected = {
        "users", "freelancer_profiles", "client_profiles", "skills", "user_skills", "jobs", "job_skills",
        "applications", "saved_jobs", "token_transactions", "notifications", "activities", "conversations",
        "conversation_participants", "messages", "kb_documents", "kb_chunks", "ai_chat_sessions",
        "ai_chat_messages", "refresh_tokens", "alembic_version",
    }
    assert expected <= tables


async def test_unique_email(db_engine):
    async with db_engine.connect() as conn:
        await _insert_user(conn, "a@example.com")
        with pytest.raises(IntegrityError):
            await _insert_user(conn, "a@example.com")


async def test_one_application_per_job_and_freelancer(db_engine):
    async with db_engine.connect() as conn:
        client = await _insert_user(conn, "c@example.com", "client")
        freelancer = await _insert_user(conn, "f@example.com")
        job = await _insert_job(conn, client)
        sql = text("INSERT INTO applications (id, job_id, freelancer_id, tokens_spent) VALUES (:id, :j, :f, 5)")
        await conn.execute(sql, {"id": uuid.uuid4(), "j": job, "f": freelancer})
        with pytest.raises(IntegrityError):
            await conn.execute(sql, {"id": uuid.uuid4(), "j": job, "f": freelancer})


async def test_unique_saved_job(db_engine):
    async with db_engine.connect() as conn:
        client = await _insert_user(conn, "c@example.com", "client")
        freelancer = await _insert_user(conn, "f@example.com")
        job = await _insert_job(conn, client)
        sql = text("INSERT INTO saved_jobs (user_id, job_id) VALUES (:u, :j)")
        await conn.execute(sql, {"u": freelancer, "j": job})
        with pytest.raises(IntegrityError):
            await conn.execute(sql, {"u": freelancer, "j": job})


async def test_token_balance_cannot_go_negative(db_engine):
    async with db_engine.connect() as conn:
        with pytest.raises(IntegrityError):
            await _insert_user(conn, "neg@example.com", balance=-1)


async def test_role_must_be_valid(db_engine):
    async with db_engine.connect() as conn:
        with pytest.raises(IntegrityError):
            await _insert_user(conn, "r@example.com", role="superuser")
