"""Извлечение текста из PDF: MarkItDown → pdfplumber → pymupdf."""

from __future__ import annotations

import io
import logging
import tempfile
from pathlib import Path

import fitz
import pdfplumber

logger = logging.getLogger(__name__)

MIN_TEXT_LENGTH = 40

_markitdown_instance: object | None = None


def _markitdown_available() -> bool:
    try:
        import markitdown  # noqa: F401
    except ImportError:
        return False
    return True


def _get_markitdown():
    global _markitdown_instance
    if _markitdown_instance is None:
        from markitdown import MarkItDown

        _markitdown_instance = MarkItDown()
    return _markitdown_instance


def extract_text_from_pdf(pdf_bytes: bytes) -> tuple[str, str]:
    """Возвращает (текст/markdown, способ извлечения)."""
    markdown_text, md_ok = _extract_with_markitdown(pdf_bytes)
    if md_ok and len(markdown_text.strip()) >= MIN_TEXT_LENGTH:
        return markdown_text, "markitdown"

    fallback_text, fallback_method = _extract_with_pdfplumber_pymupdf(pdf_bytes)
    if markdown_text.strip() and len(fallback_text.strip()) < len(markdown_text.strip()):
        return markdown_text, "markitdown (частично)"

    if fallback_text.strip():
        if markdown_text.strip():
            combined = f"{markdown_text}\n\n---\n\n{fallback_text}"
            return combined, "markitdown+pdfplumber"
        return fallback_text, fallback_method

    if markdown_text.strip():
        return markdown_text, "markitdown (мало текста)"

    return "", "низкое качество текста"


def _extract_with_markitdown(pdf_bytes: bytes) -> tuple[str, bool]:
    if not _markitdown_available():
        logger.info("MarkItDown недоступен (нужен Python 3.10+ и pip install markitdown[pdf])")
        return "", False
    try:
        md = _get_markitdown()
        text = _convert_pdf_bytes(md, pdf_bytes)
        return text.strip(), bool(text.strip())
    except Exception as exc:
        logger.warning("MarkItDown extraction failed: %s", exc)
        return "", False


def _convert_pdf_bytes(md: object, pdf_bytes: bytes) -> str:
    """MarkItDown: stream → tempfile fallback."""
    stream = io.BytesIO(pdf_bytes)

    if hasattr(md, "convert_stream"):
        result = md.convert_stream(stream, file_extension=".pdf")  # type: ignore[attr-defined]
        return _result_to_text(result)

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(pdf_bytes)
        tmp_path = Path(tmp.name)

    try:
        result = md.convert(str(tmp_path))  # type: ignore[attr-defined]
        return _result_to_text(result)
    finally:
        tmp_path.unlink(missing_ok=True)


def _result_to_text(result: object) -> str:
    for attr in ("text_content", "markdown", "text"):
        value = getattr(result, attr, None)
        if isinstance(value, str) and value.strip():
            return value
    return str(result)


def _extract_with_pdfplumber_pymupdf(pdf_bytes: bytes) -> tuple[str, str]:
    plumber_text = _extract_with_pdfplumber(pdf_bytes).strip()
    mupdf_text = _extract_with_pymupdf(pdf_bytes).strip()

    if plumber_text and mupdf_text:
        if mupdf_text in plumber_text:
            combined = plumber_text
        elif plumber_text in mupdf_text:
            combined = mupdf_text
        else:
            combined = f"{plumber_text}\n\n{mupdf_text}"
        method = "pdfplumber+pymupdf"
    elif plumber_text:
        combined = plumber_text
        method = "pdfplumber"
    elif mupdf_text:
        combined = mupdf_text
        method = "pymupdf"
    else:
        return "", "низкое качество текста"

    if len(combined) < MIN_TEXT_LENGTH:
        return combined, "низкое качество текста"
    return combined, method


def extract_tables_from_pdf(pdf_bytes: bytes) -> list[tuple[str, str]]:
    """Пары ключ-значение из таблиц PDF (дополнение к MarkItDown)."""
    pairs: list[tuple[str, str]] = []
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page_index, page in enumerate(pdf.pages, start=1):
                tables = page.extract_tables() or []
                for table_index, table in enumerate(tables, start=1):
                    for row_index, row in enumerate(table, start=1):
                        if not row or len(row) < 2:
                            continue
                        key = _cell_to_str(row[0])
                        value = _cell_to_str(row[1])
                        if key:
                            pairs.append((key, value))
                        elif value and len(row) > 2:
                            pairs.append(
                                (f"строка_{page_index}_{table_index}_{row_index}", value),
                            )
    except Exception as exc:
        logger.warning("Table extraction failed: %s", exc)
    return pairs


def _extract_with_pdfplumber(pdf_bytes: bytes) -> str:
    parts: list[str] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                parts.append(page_text)
    return "\n\n".join(parts)


def _extract_with_pymupdf(pdf_bytes: bytes) -> str:
    parts: list[str] = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page in doc:
            parts.append(page.get_text())
    return "\n\n".join(parts)


def _cell_to_str(cell: object | None) -> str:
    if cell is None:
        return ""
    return str(cell).strip()
