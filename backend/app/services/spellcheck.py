"""Проверка текста: Yandex (орфография) + LanguageTool (пунктуация) + AI (грамматика)."""

from __future__ import annotations

import logging
import re
import unicodedata

import httpx

from app.core.config import get_settings
from app.schemas.spellcheck import SpellcheckMistake, SpellcheckRequest, SpellcheckResponse
from app.schemas.spellcheck_ai import SpellcheckAiResult, SpellcheckChunkResult
from app.services.ai_health import check_ai_health
from app.services.ai_service import AIService, AIServiceError
from app.services.languagetool import check_with_languagetool
from app.utils.text_chunks import iter_text_chunks, needs_chunking

logger = logging.getLogger(__name__)

CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
YANDEX_SPELLER_URL = "https://speller.yandex.net/services/spellservice.json/checkText"

SPELLCHECK_SYSTEM_PROMPT = """Ты редактор текстов на русском и английском языках.

Найди явные ошибки пунктуации, грамматики и опечатки в переданном тексте.
НЕ меняй аббревиатуры, названия организаций и сокращения (ВГНКИ, ФГБУ и т.п.),
если они уже написаны в тексте.
НЕ заменяй слова на другие по смыслу (например «тест» на название организации).

Верни JSON:
{
  "corrected_text": "текст с исправлениями только из списка mistakes",
  "mistakes": [
    {"original": "ошибочный фрагмент", "corrected": "исправление", "type": "grammar"}
  ]
}

Правила:
- type: spelling | punctuation | grammar | typo
- mistakes — только реальные исправления; если ошибок нет, mistakes: []
- corrected_text должен совпадать с исходным текстом, кроме фрагментов из mistakes
- Не выдумывай исправления"""

SPELLCHECK_CHUNK_PROMPT = """Ты редактор. Проверь ТОЛЬКО переданный фрагмент.

Верни JSON:
{
  "corrected_fragment": "фрагмент с исправлениями только из mistakes",
  "mistakes": [{"original": "...", "corrected": "...", "type": "spelling"}]
}

Не меняй названия и аббревиатуры. Если ошибок нет — mistakes: []."""

SPELL_CHUNK_MAX = 3500
AI_CHUNK_MAX = 1200
MAX_AI_CHUNK_TASKS = 40
YANDEX_TIMEOUT = 30.0

_EN_FALLBACK: dict[str, tuple[str, str]] = {
    "teh": ("the", "spelling"),
    "recieve": ("receive", "spelling"),
    "occured": ("occurred", "spelling"),
    "labratory": ("laboratory", "spelling"),
}


async def check_spelling(request: SpellcheckRequest) -> SpellcheckResponse:
    logger.info("Spellcheck requested (%s chars)", len(request.text))
    text = request.text
    sources: list[str] = []
    mistakes: list[SpellcheckMistake] = []
    corrected = text
    chunks_count = 1
    yandex_ok = False

    if _should_use_yandex(text):
        yandex_result, yandex_ok = _check_with_yandex_speller(text)
        chunks_count = max(chunks_count, yandex_result.chunks_count)
        if yandex_ok:
            sources.append("yandex")
            corrected = yandex_result.corrected_text
            mistakes.extend(_real_mistakes(yandex_result.mistakes))

    lt_result, lt_ok = check_with_languagetool(corrected, skip_spelling=yandex_ok)
    chunks_count = max(chunks_count, lt_result.chunks_count)
    if lt_ok:
        sources.append("languagetool")
        corrected = lt_result.corrected_text
        mistakes.extend(_real_mistakes(lt_result.mistakes))

    base = _spellcheck_response(
        text,
        corrected,
        _mistakes_or_info(_dedupe_mistakes(mistakes)),
        chunks_count=chunks_count,
        sources=sources,
    )

    settings = get_settings()
    ai_status = "disabled"
    ai_error = ""
    if settings.openai_api_key:
        try:
            ai_result = await _check_with_ai(text)
            sources = [*sources, "ai"]
            ai_status = "used"
            return _merge_ai_into_base(text, base, ai_result, sources, ai_status=ai_status)
        except AIServiceError as exc:
            logger.warning("AI spellcheck failed: %s", exc)
            ai_status = "failed"
            ai_health = await check_ai_health()
            ai_error = str(ai_health.get("message", ""))

    if not yandex_ok and not lt_ok and not mistakes:
        return _check_english_fallback(text)

    return _spellcheck_response(
        text,
        base.corrected_text,
        base.mistakes,
        chunks_count=base.chunks_count,
        sources=base.sources,
        ai_status=ai_status,
        ai_error=ai_error,
    )


async def _check_with_ai(text: str) -> SpellcheckResponse:
    if needs_chunking(text):
        return await _check_with_ai_chunked(text)
    return await _check_with_ai_single(text)


async def _check_with_ai_single(text: str) -> SpellcheckResponse:
    service = AIService()
    result = await service.structured_output(
        system_prompt=SPELLCHECK_SYSTEM_PROMPT,
        user_prompt=f"Проверь текст:\n\n{text}",
        response_model=SpellcheckAiResult,
    )
    mistakes = _filter_mistakes(result.mistakes, text)
    corrected = _apply_listed_corrections(text, mistakes)
    return _spellcheck_response(text, corrected, _mistakes_or_info(mistakes))


async def _check_with_ai_chunked(text: str) -> SpellcheckResponse:
    chunks = iter_text_chunks(text, max_size=AI_CHUNK_MAX)
    chunks = [c for c in chunks if c.strip()][:MAX_AI_CHUNK_TASKS]
    logger.info("AI spellcheck: %s chunks for %s chars", len(chunks), len(text))

    service = AIService()
    corrected_parts: list[str] = []
    all_mistakes: list[SpellcheckMistake] = []

    for index, chunk in enumerate(chunks):
        if len(chunk.strip()) < 2:
            corrected_parts.append(chunk)
            continue
        try:
            result = await service.structured_output(
                system_prompt=SPELLCHECK_CHUNK_PROMPT,
                user_prompt=f"Фрагмент {index + 1}/{len(chunks)}:\n\n{chunk}",
                response_model=SpellcheckChunkResult,
            )
            mistakes = _filter_mistakes(result.mistakes, chunk)
            corrected_parts.append(_apply_listed_corrections(chunk, mistakes))
            all_mistakes.extend(mistakes)
        except AIServiceError:
            corrected_parts.append(chunk)

    corrected = "".join(corrected_parts)
    mistakes = _dedupe_mistakes(all_mistakes)
    return _spellcheck_response(
        text,
        corrected,
        _mistakes_or_info(mistakes),
        chunks_count=len(chunks),
    )


def _check_with_yandex_speller(text: str) -> tuple[SpellcheckResponse, bool]:
    lang = "ru" if _is_mostly_russian(text) else "en"
    chunks = iter_text_chunks(text, max_size=SPELL_CHUNK_MAX)
    logger.info("Yandex spellcheck: %s chunks for %s chars", len(chunks), len(text))

    mistakes: list[SpellcheckMistake] = []
    corrected_parts: list[str] = []
    chunks_ok = 0
    chunks_failed = 0

    for chunk in chunks:
        if not chunk.strip():
            corrected_parts.append(chunk)
            continue
        corrected_chunk, chunk_mistakes, ok = _yandex_spell_chunk(chunk, lang)
        corrected_parts.append(corrected_chunk)
        mistakes.extend(chunk_mistakes)
        if ok:
            chunks_ok += 1
        else:
            chunks_failed += 1

    corrected = "".join(corrected_parts)
    mistakes = _dedupe_mistakes(mistakes)
    yandex_ok = chunks_ok > 0

    if chunks_failed > 0 and not yandex_ok:
        mistakes = [
            SpellcheckMistake(
                original="(система)",
                corrected="Yandex.Speller недоступен (сеть или блокировка speller.yandex.net)",
                type="info",
            ),
        ]
    elif not mistakes:
        mistakes = [_no_mistakes_info()]

    response = _spellcheck_response(text, corrected, mistakes, chunks_count=len(chunks))
    return response, yandex_ok


def _yandex_spell_chunk(
    text: str,
    lang: str,
) -> tuple[str, list[SpellcheckMistake], bool]:
    try:
        response = httpx.post(
            YANDEX_SPELLER_URL,
            data={"text": text, "lang": lang, "options": "0", "format": "plain"},
            timeout=YANDEX_TIMEOUT,
        )
        response.raise_for_status()
        errors: list[dict] = response.json()
    except Exception as exc:
        logger.warning("Yandex.Speller request failed: %s", exc)
        return text, [], False

    corrected = text
    mistakes: list[SpellcheckMistake] = []
    for err in errors:
        word = str(err.get("word", ""))
        suggestions = err.get("s") or []
        if not word or not suggestions:
            continue
        suggestion = str(suggestions[0])
        if _normalize_token(suggestion) == _normalize_token(word):
            continue
        mistakes.append(
            SpellcheckMistake(original=word, corrected=suggestion, type="spelling"),
        )
        corrected = corrected.replace(word, suggestion)

    return corrected, mistakes, True


def _check_english_fallback(text: str) -> SpellcheckResponse:
    lt_result, lt_ok = check_with_languagetool(text, skip_spelling=False)
    if lt_ok:
        return lt_result

    mistakes: list[SpellcheckMistake] = []
    corrected = text

    for wrong, (right, mistake_type) in _EN_FALLBACK.items():
        pattern = re.compile(re.escape(wrong), re.IGNORECASE)

        def replacer(match: re.Match[str], *, r=right, t=mistake_type) -> str:
            original = match.group(0)
            mistakes.append(SpellcheckMistake(original=original, corrected=r, type=t))
            return r if original.islower() else r.capitalize()

        corrected = pattern.sub(replacer, corrected)

    return _spellcheck_response(text, corrected, _mistakes_or_info(mistakes))


def _merge_ai_into_base(
    text: str,
    base: SpellcheckResponse,
    ai: SpellcheckResponse,
    sources: list[str],
    *,
    ai_status: str = "used",
) -> SpellcheckResponse:
    ai_mistakes = _filter_mistakes(_real_mistakes(ai.mistakes), text)
    merged_mistakes = _dedupe_mistakes(_real_mistakes(base.mistakes) + ai_mistakes)
    corrected = base.corrected_text

    for mistake in ai_mistakes:
        if mistake.original in corrected:
            corrected = corrected.replace(mistake.original, mistake.corrected)

    return _spellcheck_response(
        text,
        corrected,
        _mistakes_or_info(merged_mistakes),
        chunks_count=max(base.chunks_count, ai.chunks_count),
        sources=sources,
        ai_status=ai_status,
    )


def _apply_listed_corrections(text: str, mistakes: list[SpellcheckMistake]) -> str:
    corrected = text
    for mistake in mistakes:
        if mistake.original in corrected:
            corrected = corrected.replace(mistake.original, mistake.corrected)
    return corrected


def _should_use_yandex(text: str) -> bool:
    return len(CYRILLIC_RE.findall(text)) > 0 or _is_mostly_russian(text)


def _is_mostly_russian(text: str) -> bool:
    cyrillic = len(CYRILLIC_RE.findall(text))
    latin = sum(1 for c in text if c.isascii() and c.isalpha())
    return cyrillic > latin


def _normalize_token(value: str) -> str:
    return unicodedata.normalize("NFKC", value.strip().casefold())


def _filter_mistakes(
    mistakes: list[SpellcheckMistake],
    source_text: str,
) -> list[SpellcheckMistake]:
    result: list[SpellcheckMistake] = []
    for mistake in mistakes:
        original = mistake.original.strip()
        corrected = mistake.corrected.strip()
        if original.lower() in ("(нет)", "(none)", ""):
            continue
        if _normalize_token(original) == _normalize_token(corrected):
            continue
        if original not in source_text:
            continue
        result.append(
            SpellcheckMistake(
                original=mistake.original,
                corrected=mistake.corrected,
                type=mistake.type,
            ),
        )
    return result


def _dedupe_mistakes(mistakes: list[SpellcheckMistake]) -> list[SpellcheckMistake]:
    seen: set[tuple[str, str]] = set()
    result: list[SpellcheckMistake] = []
    for mistake in mistakes:
        key = (mistake.original.lower(), mistake.corrected.lower())
        if key in seen:
            continue
        seen.add(key)
        result.append(mistake)
    return result


def _real_mistakes(mistakes: list[SpellcheckMistake]) -> list[SpellcheckMistake]:
    return [m for m in mistakes if m.type != "info"]


def _mistakes_or_info(mistakes: list[SpellcheckMistake]) -> list[SpellcheckMistake]:
    return mistakes if mistakes else [_no_mistakes_info()]


def _no_mistakes_info() -> SpellcheckMistake:
    return SpellcheckMistake(original="(нет)", corrected="(нет)", type="info")


def _spellcheck_response(
    text: str,
    corrected_text: str,
    mistakes: list[SpellcheckMistake],
    *,
    chunks_count: int = 1,
    sources: list[str] | None = None,
    ai_status: str = "disabled",
    ai_error: str = "",
) -> SpellcheckResponse:
    return SpellcheckResponse(
        corrected_text=corrected_text,
        mistakes=mistakes,
        char_count=len(text),
        chunks_count=chunks_count,
        sources=sources or [],
        ai_status=ai_status,
        ai_error=ai_error,
    )
