import asyncio
import logging
import re
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text

from app.api.routes import (
    admin, applications, assistant, auth, conversations, dashboard, jobs, notifications, saved_jobs, tokens, users, ws,
)
from app.core.config import settings
from app.db.session import SessionLocal
from app.models import KbDocument
from app.schemas.common import CamelModel
from app.schemas.job import CATEGORIES
from app.services import kb_indexing, llm

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("skilllink")


class RedactTokens(logging.Filter):
    """The WebSocket URL carries the access token (/ws?token=...); keep it out of the logs."""

    pattern = re.compile(r"(token=)[^\s&\"']+")

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if "token=" in message:
            record.msg, record.args = self.pattern.sub(r"\1[redacted]", message), ()
        return True


for _name in ("uvicorn.error", "uvicorn.access"):
    logging.getLogger(_name).addFilter(RedactTokens())


async def keep_kb_indexed() -> None:
    """Background startup work: index the guide (retrying until the embedding model is
    reachable), then load the chat model so the first question does not wait for it."""
    delay = 10
    while True:
        try:
            async with SessionLocal() as db:
                sync = await kb_indexing.sync_files(db)
                result = await kb_indexing.index_pending(db)
            log.info("Knowledge base ready: sync=%s index=%s", sync, result)
            break
        except Exception as exc:  # noqa: BLE001
            log.warning("Knowledge base indexing failed (%s); retrying in %ss", exc, delay)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 120)
    try:
        await llm.warm_up()
        log.info("Chat model %s loaded", settings.llm_model)
    except Exception as exc:  # noqa: BLE001
        log.warning("Chat model warm-up failed (%s); it will load on the first question", exc)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(keep_kb_indexed()) if settings.kb_dir else None
    yield
    if task and not task.done():
        task.cancel()


app = FastAPI(title="SkillLink API", version="1.0.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json")

# Only needed when the UI is hosted at another address (CORS_ORIGINS in .env).
if settings.cors_origin_list:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"])


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = exc.errors()
    first = errors[0] if errors else {}
    message = str(first.get("msg", "Invalid request.")).removeprefix("Value error, ")
    field = ".".join(str(p) for p in first.get("loc", [])[1:])
    return JSONResponse(status_code=422, content={
        "detail": message if not field or field in message else f"{field}: {message}",
        "errors": [{"loc": e.get("loc"), "msg": e.get("msg")} for e in errors],
    })


api = APIRouter(prefix="/api")


class PlatformRules(CamelModel):
    """Numbers and lists the UI shows, so they are written in one place only."""
    welcome_bonus: int
    application_cost: int
    assistant_cost: int
    categories: list[str]
    support_email: str


@api.get("/rules", response_model=PlatformRules, tags=["rules"])
async def platform_rules():
    return PlatformRules(welcome_bonus=settings.welcome_bonus, application_cost=settings.application_token_cost,
                         assistant_cost=settings.assistant_token_cost, categories=CATEGORIES,
                         support_email=settings.support_email)


@api.get("/health", tags=["health"])
async def health():
    result = {"db": "error", "ollama": "error", "models": {}, "kb": {}}
    status_code = 200
    try:
        async with SessionLocal() as db:
            await db.execute(text("SELECT 1"))
            documents = await db.scalar(select(func.count()).select_from(KbDocument))
            indexed = await db.scalar(select(func.count()).select_from(KbDocument)
                                      .where(KbDocument.indexed_hash == KbDocument.content_hash))
        result["db"] = "ok"
        result["kb"] = {"documents": documents, "indexed": indexed}
    except Exception:  # noqa: BLE001
        status_code = 503
    try:
        names = await llm.list_models()
        result["ollama"] = "ok"

        def present(model: str) -> bool:
            wanted = model if ":" in model else f"{model}:latest"
            return wanted in names or model in names

        result["models"] = {settings.llm_model: present(settings.llm_model),
                            settings.embed_model: present(settings.embed_model)}
    except Exception:  # noqa: BLE001
        pass
    return JSONResponse(result, status_code=status_code)


for module in (auth, users, jobs, applications, saved_jobs, tokens, notifications, dashboard,
               conversations, assistant, admin):
    api.include_router(module.router)

app.include_router(api)
app.include_router(ws.router)
