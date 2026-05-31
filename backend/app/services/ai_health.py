"""Диагностика подключения к GateLLM / OpenAI-compatible API."""

from __future__ import annotations

import json
import logging

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

DEPRECATED_BASE_URL = "https://api.gatellm.ru/v1"
RECOMMENDED_BASE_URL = "https://gatellm.ru/v1"


async def check_ai_health() -> dict[str, str | bool]:
    settings = get_settings()

    if not settings.openai_api_key:
        return {
            "status": "disabled",
            "configured": False,
            "message": "OPENAI_API_KEY не задан в backend/.env",
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        }

    if settings.openai_base_url.rstrip("/") == DEPRECATED_BASE_URL.rstrip("/"):
        return {
            "status": "misconfigured",
            "configured": True,
            "message": (
                "Неверный OPENAI_BASE_URL: api.gatellm.ru не существует (NXDOMAIN). "
                f"Используйте {RECOMMENDED_BASE_URL}"
            ),
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        }

    url = settings.openai_base_url.rstrip("/") + "/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.openai_model,
                    "messages": [{"role": "user", "content": "Ответь JSON: {\"ok\": true}"}],
                    "response_format": {"type": "json_object"},
                    "max_tokens": 16,
                },
            )
    except httpx.ConnectError as exc:
        logger.warning("AI health check connect error: %s", exc)
        return {
            "status": "unreachable",
            "configured": True,
            "message": (
                f"Не удаётся подключиться к {settings.openai_base_url}: {exc}. "
                f"Проверьте URL (рекомендуется {RECOMMENDED_BASE_URL}) и интернет."
            ),
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        }
    except httpx.HTTPError as exc:
        return {
            "status": "error",
            "configured": True,
            "message": f"Ошибка HTTP: {exc}",
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        }

    if response.status_code == 402:
        return {
            "status": "no_balance",
            "configured": True,
            "message": "GateLLM: недостаточно средств на балансе. Пополните на https://gatellm.ru/dashboard",
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        }

    if response.status_code == 401:
        return {
            "status": "auth_error",
            "configured": True,
            "message": "Неверный OPENAI_API_KEY. Создайте новый ключ на https://gatellm.ru/dashboard",
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        }

    if response.status_code == 400:
        detail = _parse_error_body(response.text)
        if "not available" in detail.lower():
            return {
                "status": "bad_model",
                "configured": True,
                "message": (
                    f"Модель «{settings.openai_model}» недоступна в GateLLM. "
                    "Укажите ID из списка: GET /v1/models, например openai/gpt-4o-mini"
                ),
                "base_url": settings.openai_base_url,
                "model": settings.openai_model,
            }
        return {
            "status": "bad_request",
            "configured": True,
            "message": detail or response.text[:200],
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        }

    if response.is_error:
        return {
            "status": "error",
            "configured": True,
            "message": _parse_error_body(response.text) or f"HTTP {response.status_code}",
            "base_url": settings.openai_base_url,
            "model": settings.openai_model,
        }

    return {
        "status": "ok",
        "configured": True,
        "message": "AI (GateLLM) доступен",
        "base_url": settings.openai_base_url,
        "model": settings.openai_model,
    }


def _parse_error_body(text: str) -> str:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return text[:200]
    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err.get("error") or err)
        if isinstance(err, str):
            return err
    return text[:200]
