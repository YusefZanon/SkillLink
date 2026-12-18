from functools import lru_cache
from typing import Literal
from urllib.parse import quote

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_JWT_SECRET_LENGTH = 32
MIN_ADMIN_PASSWORD_LENGTH = 8
# Passwords that were published in this repository, so anyone can try them.
PUBLIC_PASSWORDS = ("change-me-Admin1", "Admin12345", "Demo12345")


def _is_placeholder(value: str) -> bool:
    return not value.strip() or "change-me" in value.lower()


class Settings(BaseSettings):
    # hide_input_in_errors: a startup error must not print the secrets it complains about.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    # Database. DATABASE_URL wins when set; otherwise it is built from the POSTGRES_* values.
    database_url: str = ""
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "skilllink"
    postgres_password: str = "skilllink"
    postgres_db: str = "skilllink"
    # NullPool avoids sharing connections across event loops (used by tests).
    db_nullpool: bool = False

    # Auth (no default secret: startup fails until JWT_SECRET is set)
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    refresh_cookie_name: str = "sl_refresh"
    # Comma-separated addresses of a UI hosted elsewhere. Empty = UI and API share one address.
    cors_origins: str = ""

    # Failed logins allowed per account and address, and per address, within 15 minutes.
    login_max_failures: int = 5
    login_max_failures_per_address: int = 50
    registrations_per_hour: int = 30

    # First admin
    admin_email: str = "admin@skilllink.app"
    admin_password: str = ""

    # AI
    ollama_url: str = "http://ollama:11434"
    llm_model: str = "qwen3.5:4b"
    embed_model: str = "bge-m3"
    embed_dim: int = 1024
    assistant_rate_limit_per_minute: int = 10
    rag_top_k: int = 5
    # Minimum cosine similarity for a chunk to count as relevant.
    rag_min_similarity: float = 0.45
    rag_history_turns: int = 6
    kb_dir: str = "/app/kb"

    # Business rules
    welcome_bonus: int = 40
    application_token_cost: int = 5
    assistant_token_cost: int = 5  # per answer written by the AI model
    support_email: str = "support@skilllink.example"

    # Limits
    max_message_length: int = 4000
    max_question_length: int = 1000

    # Demo accounts share a public password, so they are opt-in.
    seed_demo_data: bool = False

    @model_validator(mode="after")
    def build_database_url(self) -> "Settings":
        if not self.database_url:
            # Escape the credentials: characters such as @ / % would otherwise break the URL.
            user, password, name = (quote(v, safe="") for v in (
                self.postgres_user, self.postgres_password, self.postgres_db))
            self.database_url = (
                f"postgresql+asyncpg://{user}:{password}@{self.postgres_host}:{self.postgres_port}/{name}")
        return self

    @model_validator(mode="after")
    def refuse_unsafe_secrets(self) -> "Settings":
        problems = []
        if _is_placeholder(self.jwt_secret):
            problems.append("JWT_SECRET is missing or still a placeholder.")
        elif len(self.jwt_secret) < MIN_JWT_SECRET_LENGTH:
            problems.append(f"JWT_SECRET is too short (at least {MIN_JWT_SECRET_LENGTH} characters).")
        if _is_placeholder(self.admin_password) or self.admin_password in PUBLIC_PASSWORDS:
            problems.append("ADMIN_PASSWORD is missing or uses a value published in the repository.")
        elif len(self.admin_password) < MIN_ADMIN_PASSWORD_LENGTH:
            problems.append(f"ADMIN_PASSWORD is too short (at least {MIN_ADMIN_PASSWORD_LENGTH} characters).")
        if problems:
            raise ValueError("Unsafe settings, refusing to start. Fix these in .env: " + " ".join(problems))
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SAMESITE=none only works with COOKIE_SECURE=true (HTTPS).")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


TOKEN_PACKAGES = [
    {"id": "starter", "name": "Starter", "tokens": 50, "price_usd": 5},
    {"id": "pro", "name": "Pro", "tokens": 150, "price_usd": 12},
    {"id": "business", "name": "Business", "tokens": 400, "price_usd": 25},
]
