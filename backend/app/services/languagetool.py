"""LanguageTool — пунктуация и грамматика (ru/en)."""

from __future__ import annotations

import logging
import re

import httpx

from app.core.config import get_settings
from app.schemas.spellcheck import SpellcheckMistake, SpellcheckResponse
from app.utils.text_chunks import iter_text_chunks

logger = logging.getLogger(__name__)

CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
LT_CHUNK_MAX = 8000
LT_TIMEOUT = 45.0
SKIP_LT_CATEGORIES = frozenset({"STYLE", "REDUNDANCY", "CLARITY", "CASING"})


def check_with_languagetool(
    text: str,
    *,
    skip_spelling: bool = False,
) -> tuple[SpellcheckResponse, bool]:
    lang = _lt_language(text)
    chunks = iter_text_chunks(text, max_size=LT_CHUNK_MAX)
    logger.info("LanguageTool: %s chunks for %s chars (lang=%s)", len(chunks), len(text), lang)

    settings = get_settings()
    url = settings.languagetool_url.rstrip("/") + "/check"

    mistakes: list[SpellcheckMistake] = []
    corrected_parts: list[str] = []
    chunks_ok = 0
    chunks_failed = 0

    for chunk in chunks:
        if not chunk.strip():
            corrected_parts.append(chunk)
            continue
        chunk_corrected, chunk_mistakes, ok = _lt_check_chunk(
            chunk,
            lang=lang,
            url=url,
            skip_spelling=skip_spelling,
        )
        corrected_parts.append(chunk_corrected)
        mistakes.extend(chunk_mistakes)
        if ok:
            chunks_ok += 1
        else:
            chunks_failed += 1

    corrected = "".join(corrected_parts)
    mistakes = _dedupe_mistakes(mistakes)
    lt_ok = chunks_ok > 0

    if chunks_failed > 0 and not lt_ok:
        response_mistakes = [
            SpellcheckMistake(
                original="(система)",
                corrected="LanguageTool недоступен (api.languagetool.org)",
                type="info",
            ),
        ]
    elif not mistakes:
        response_mistakes = [
            SpellcheckMistake(original="(нет)", corrected="(нет)", type="info"),
        ]
    else:
        response_mistakes = mistakes

    response = SpellcheckResponse(
        corrected_text=corrected,
        mistakes=response_mistakes,
        char_count=len(text),
        chunks_count=len(chunks),
        sources=["languagetool"] if lt_ok else [],
    )
    return response, lt_ok


def _lt_check_chunk(
    text: str,
    *,
    lang: str,
    url: str,
    skip_spelling: bool,
) -> tuple[str, list[SpellcheckMistake], bool]:
    try:
        response = httpx.post(
            url,
            data={"language": lang, "text": text, "enabledOnly": "false"},
            timeout=LT_TIMEOUT,
        )
        response.raise_for_status()
        matches: list[dict] = response.json().get("matches") or []
    except Exception as exc:
        logger.warning("LanguageTool request failed: %s", exc)
        return text, [], False

    applicable: list[tuple[int, int, str, str, str]] = []
    for match in matches:
        if not _should_include_lt_match(match, skip_spelling=skip_spelling):
            continue
        replacements = match.get("replacements") or []
        if not replacements:
            continue
        suggestion = str(replacements[0].get("value", ""))
        offset = int(match["offset"])
        length = int(match["length"])
        original = text[offset : offset + length]
        if not original.strip() and length == 0:
            continue
        if suggestion == original:
            continue
        applicable.append((offset, length, original, suggestion, _lt_mistake_type(match)))

    corrected = text
    mistakes: list[SpellcheckMistake] = []
    for offset, length, original, suggestion, mistake_type in sorted(
        applicable,
        key=lambda item: item[0],
        reverse=True,
    ):
        mistakes.append(
            SpellcheckMistake(original=original, corrected=suggestion, type=mistake_type),
        )
        corrected = corrected[:offset] + suggestion + corrected[offset + length :]

    return corrected, mistakes, True


def _should_include_lt_match(match: dict, *, skip_spelling: bool) -> bool:
    rule = match.get("rule") or {}
    category = str((rule.get("category") or {}).get("id", ""))
    issue_type = str(rule.get("issueType", ""))

    if category in SKIP_LT_CATEGORIES:
        return False
    if skip_spelling and issue_type == "misspelling":
        return False
    return True


def _lt_mistake_type(match: dict) -> str:
    rule = match.get("rule") or {}
    category = str((rule.get("category") or {}).get("id", "")).upper()
    issue_type = str(rule.get("issueType", ""))

    if category == "PUNCTUATION" or "PUNCT" in category:
        return "punctuation"
    if issue_type in ("whitespace", "typographical"):
        return "punctuation"
    if issue_type == "misspelling" or category == "TYPOS":
        return "spelling"
    return "grammar"


def _lt_language(text: str) -> str:
    cyrillic = len(CYRILLIC_RE.findall(text))
    latin = sum(1 for c in text if c.isascii() and c.isalpha())
    return "ru" if cyrillic >= latin else "en-US"


def _dedupe_mistakes(mistakes: list[SpellcheckMistake]) -> list[SpellcheckMistake]:
    seen: set[tuple[str, str, str]] = set()
    result: list[SpellcheckMistake] = []
    for mistake in mistakes:
        key = (mistake.original, mistake.corrected, mistake.type)
        if key in seen:
            continue
        seen.add(key)
        result.append(mistake)
    return result
