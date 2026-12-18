"""The app must not start with missing or published secrets."""
import pytest
from pydantic import ValidationError
from sqlalchemy import select, text
from sqlalchemy.engine import make_url

from app import bootstrap
from app.core.config import PUBLIC_PASSWORDS, Settings, settings
from app.core.security import hash_password
from app.models import User
from tests.conftest import register

GOOD = {"jwt_secret": "x7" * 20, "admin_password": "a-Private-1", "database_url": ""}


def build(**overrides) -> Settings:
    return Settings(_env_file=None, **{**GOOD, **overrides})


def test_good_settings_are_accepted():
    assert build().jwt_secret == GOOD["jwt_secret"]


@pytest.mark.parametrize("value", ["", "   ", "change-me-to-a-long-random-string", "dev-secret-change-me", "too-short"])
def test_unsafe_jwt_secret_is_refused(value):
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        build(jwt_secret=value)


@pytest.mark.parametrize("value", ["", "short1", *PUBLIC_PASSWORDS])
def test_unsafe_admin_password_is_refused(value):
    with pytest.raises(ValidationError, match="ADMIN_PASSWORD"):
        build(admin_password=value)


def test_error_lists_every_problem_without_printing_secrets():
    with pytest.raises(ValidationError) as error:
        build(jwt_secret="my-short-key", admin_password="Demo12345")
    message = str(error.value)
    assert "JWT_SECRET" in message and "ADMIN_PASSWORD" in message
    assert "my-short-key" not in message and "Demo12345" not in message


@pytest.mark.parametrize("password", ["plain", "p@ss/w:rd", "100%#real?", "a+b c&d"])
def test_database_password_survives_the_url(password):
    url = make_url(build(postgres_password=password, postgres_host="db").database_url)
    assert (url.password, url.host, url.port, url.database) == (password, "db", 5432, settings.postgres_db)


def test_cross_site_cookies_need_https():
    with pytest.raises(ValidationError, match="COOKIE_SECURE"):
        build(cookie_samesite="none", cookie_secure=False)


def test_explicit_database_url_wins():
    url = "postgresql+asyncpg://u:p@elsewhere:5433/other"
    assert build(database_url=url).database_url == url


async def test_admin_with_a_published_password_is_rotated(client, db_engine):
    await register(client, "client", email=settings.admin_email)
    async with db_engine.begin() as conn:
        await conn.execute(text("UPDATE users SET role='admin', password_hash=:h WHERE email=:e"),
                           {"h": hash_password(PUBLIC_PASSWORDS[0]), "e": settings.admin_email})
    await bootstrap.ensure_admin()

    async def login(password: str) -> int:
        body = {"email": settings.admin_email, "password": password}
        return (await client.post("/api/auth/login", json=body)).status_code

    assert (await client.post("/api/auth/refresh")).status_code == 401  # old sessions end
    assert await login(PUBLIC_PASSWORDS[0]) == 401
    assert await login(settings.admin_password) == 200


async def test_admin_with_a_private_password_is_left_alone(client, db_engine):
    await bootstrap.ensure_admin()
    async with db_engine.begin() as conn:
        before = await conn.scalar(select(User.password_hash).where(User.email == settings.admin_email))
    await bootstrap.ensure_admin()
    async with db_engine.begin() as conn:
        after = await conn.scalar(select(User.password_hash).where(User.email == settings.admin_email))
    assert before == after
