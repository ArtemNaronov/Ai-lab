import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.services.ai_health import DEPRECATED_BASE_URL, check_ai_health

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    setup_logging()
    settings = get_settings()
    logger.info("Starting backend (env=%s)", settings.app_env)
    if settings.openai_api_key:
        ai_health = await check_ai_health()
        logger.info("AI status: %s — %s", ai_health.get("status"), ai_health.get("message"))
        if settings.openai_base_url.rstrip("/") == DEPRECATED_BASE_URL.rstrip("/"):
            logger.error(
                "OPENAI_BASE_URL=%s неверный; используйте https://gatellm.ru/v1",
                settings.openai_base_url,
            )
    yield
    logger.info("Shutting down backend")


app = FastAPI(title="API лабораторного ассистента", version="0.1.0", lifespan=lifespan)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Внутренняя ошибка сервера"})
