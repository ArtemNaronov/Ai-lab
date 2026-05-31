"""AI abstraction — non-deterministic tasks only (spellcheck, extraction, etc.)."""

from __future__ import annotations

import json
import logging
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

MAX_RETRIES = 3


class AIServiceError(Exception):
    pass


class AIService:
    def __init__(self) -> None:
        self._settings = get_settings()

    async def structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        """Call OpenAI with JSON schema validation and retries."""
        if not self._settings.openai_api_key:
            raise AIServiceError("OPENAI_API_KEY is not configured")

        last_error: Exception | None = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                raw = await self._call_openai(system_prompt=system_prompt, user_prompt=user_prompt)
                payload = json.loads(raw)
                return response_model.model_validate(payload)
            except (httpx.HTTPError, json.JSONDecodeError, ValidationError) as exc:
                last_error = exc
                detail = str(exc)
                if isinstance(exc, httpx.HTTPStatusError):
                    detail = exc.response.text[:300]
                logger.warning("AI attempt %s failed: %s", attempt, detail)

        msg = f"AI structured output failed after {MAX_RETRIES} retries"
        raise AIServiceError(msg) from last_error

    async def _call_openai(self, *, system_prompt: str, user_prompt: str) -> str:
        headers = {
            "Authorization": f"Bearer {self._settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self._settings.openai_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        base = self._settings.openai_base_url.rstrip("/")
        url = f"{base}/chat/completions"

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, headers=headers, json=body)
            if response.is_error:
                logger.warning(
                    "LLM API error %s: %s",
                    response.status_code,
                    response.text[:500],
                )
            response.raise_for_status()
            data = response.json()
            return str(data["choices"][0]["message"]["content"])
