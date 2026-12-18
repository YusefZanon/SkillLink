import os
import subprocess
import sys
import uuid
from urllib.parse import quote


def _test_database_url() -> str:
    """TEST_DATABASE_URL, or the POSTGRES_* server with the separate "<name>_test" database."""
    if os.environ.get("TEST_DATABASE_URL"):
        return os.environ["TEST_DATABASE_URL"]
    user, password, name = (quote(os.environ.get(key) or "skilllink", safe="")
                            for key in ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"))
    host, port = os.environ.get("POSTGRES_HOST") or "localhost", os.environ.get("POSTGRES_PORT") or "5432"
    return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{name}_test"


# Point the app at the test database BEFORE importing it.
os.environ["DATABASE_URL"] = _test_database_url()
os.environ["JWT_SECRET"] = "test-only-secret-0123456789-0123456789"
os.environ["ADMIN_PASSWORD"] = "Test-only-Admin1"
os.environ["DB_NULLPOOL"] = "true"
os.environ["SEED_DEMO_DATA"] = "false"
os.environ["KB_DIR"] = ""  # no background guide indexing during tests
os.environ.setdefault("ASSISTANT_RATE_LIMIT_PER_MINUTE", "5")

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from app.main import app  # noqa: E402

DB_URL = os.environ["DATABASE_URL"]


def _alembic(*args: str) -> None:
    subprocess.run([sys.executable, "-m", "alembic", *args], check=True,
                   cwd=os.path.dirname(os.path.dirname(__file__)), env=os.environ.copy())


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    _alembic("downgrade", "base")
    _alembic("upgrade", "head")
    yield


@pytest.fixture(autouse=True)
async def clean_db():
    engine = create_async_engine(DB_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        tables = (await conn.execute(text(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version'"
        ))).scalars().all()
        if tables:
            await conn.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
    await engine.dispose()
    from app.api.routes.assistant import limiter
    from app.core import ratelimit
    for each in (limiter, ratelimit.login_by_account, ratelimit.login_by_address, ratelimit.registrations):
        each.reset()
    yield


@pytest.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def db_engine():
    engine = create_async_engine(DB_URL, poolclass=NullPool)
    yield engine
    await engine.dispose()


async def register(client: httpx.AsyncClient, role: str = "freelancer", email: str | None = None,
                   name: str = "Test User", password: str = "Passw0rd!") -> dict:
    email = email or f"{role}-{uuid.uuid4().hex[:8]}@example.com"
    response = await client.post("/api/auth/register",
                                 json={"fullName": name, "email": email, "password": password, "role": role})
    assert response.status_code == 201, response.text
    body = response.json()
    return {"token": body["accessToken"], "user": body["user"], "email": email, "password": password,
            "headers": {"Authorization": f"Bearer {body['accessToken']}"}}


async def make_admin(client: httpx.AsyncClient) -> dict:
    """Registers an account and turns it into an administrator."""
    admin = await register(client, "client", name="Site Admin")
    engine = create_async_engine(DB_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE users SET role='admin' WHERE id=:id"), {"id": admin["user"]["id"]})
    await engine.dispose()
    return admin


async def create_job(client: httpx.AsyncClient, headers: dict, approved: bool = True, **overrides) -> dict:
    """Posts a job. It is opened straight away unless approved=False."""
    payload = {
        "title": "Build a React dashboard",
        "description": "We need a responsive React dashboard with charts and filters.",
        "category": "Web Development",
        "workType": "Remote",
        "budgetMin": 300,
        "budgetMax": 600,
        "paymentType": "fixed",
        "experienceLevel": "Intermediate",
        "skills": ["React", "CSS"],
    }
    payload.update(overrides)
    response = await client.post("/api/jobs", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    job = response.json()
    assert job["status"] == "pending"
    if not approved:
        return job
    engine = create_async_engine(DB_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE jobs SET status='open' WHERE id=:id"), {"id": job["id"]})
    await engine.dispose()
    return (await client.get(f"/api/jobs/{job['id']}", headers=headers)).json()
