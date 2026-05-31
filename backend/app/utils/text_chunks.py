"""Разбиение длинного текста на фрагменты с сохранением структуры."""

from __future__ import annotations

import re

DEFAULT_MAX_CHUNK = 3500
AI_SINGLE_MAX_CHARS = 1600


def needs_chunking(text: str, max_chars: int = AI_SINGLE_MAX_CHARS) -> bool:
    return len(text) > max_chars


def iter_text_chunks(text: str, max_size: int = DEFAULT_MAX_CHUNK) -> list[str]:
    """Фрагменты для проверки орфографии (абзацы → предложения)."""
    if len(text) <= max_size:
        return [text]

    chunks: list[str] = []
    buffer: list[str] = []
    buffer_len = 0

    for part in re.split(r"(\n\n+)", text):
        if not part:
            continue

        if len(part) > max_size:
            _flush(buffer, chunks)
            buffer, buffer_len = [], 0
            for piece in _split_sentences(part):
                if buffer_len + len(piece) > max_size and buffer:
                    _flush(buffer, chunks)
                    buffer, buffer_len = [], 0
                buffer.append(piece)
                buffer_len += len(piece)
            continue

        if buffer_len + len(part) > max_size and buffer:
            _flush(buffer, chunks)
            buffer, buffer_len = [], 0

        buffer.append(part)
        buffer_len += len(part)

    _flush(buffer, chunks)
    return chunks if chunks else [text]


def _flush(buffer: list[str], chunks: list[str]) -> None:
    if buffer:
        chunks.append("".join(buffer))


def _split_sentences(text: str) -> list[str]:
    """Предложения с сохранением пробелов и переводов строк."""
    parts = re.split(r"((?<=[.!?…])\s+)", text)
    return parts if parts else [text]
