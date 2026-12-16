from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "postgresql+asyncpg://skilllink:skilllink@localhost:5432/skilllink"
    test_database_url: str | None = None
    # NullPool avoids sharing connections across event loops (used by tests).
    db_nullpool: bool = False

    # Auth
    jwt_secret: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False
    refresh_cookie_name: str = "sl_refresh"

    # First admin
    admin_email: str = "admin@skilllink.app"
    admin_password: str = "Admin12345"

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
    welcome_bonus: int = 50
    token_tier_low_max: int = 300   # budget_max <= this costs token_cost_low
    token_tier_mid_max: int = 800   # budget_max <= this costs token_cost_mid
    token_cost_low: int = 5
    token_cost_mid: int = 10
    token_cost_high: int = 15

    # Limits
    max_message_length: int = 4000
    max_question_length: int = 1000

    seed_demo_data: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


def tokens_for_budget(budget_max: int) -> int:
    if budget_max <= settings.token_tier_low_max:
        return settings.token_cost_low
    if budget_max <= settings.token_tier_mid_max:
        return settings.token_cost_mid
    return settings.token_cost_high


TOKEN_PACKAGES = [
    {"id": "starter", "name": "Starter", "tokens": 50, "price_usd": 5},
    {"id": "pro", "name": "Pro", "tokens": 150, "price_usd": 12},
    {"id": "business", "name": "Business", "tokens": 400, "price_usd": 25},
]
