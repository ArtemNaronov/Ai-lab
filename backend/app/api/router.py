from fastapi import APIRouter

from app.api import export, pdf, schedule, spellcheck
from app.services.ai_health import check_ai_health

api_router = APIRouter(prefix="/api")

api_router.include_router(spellcheck.router, tags=["spellcheck"])
api_router.include_router(schedule.router, tags=["schedule"])
api_router.include_router(pdf.router, tags=["pdf"])
api_router.include_router(export.router, tags=["export"])


@api_router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@api_router.get("/health/ai")
async def health_ai() -> dict[str, str | bool]:
    return await check_ai_health()
