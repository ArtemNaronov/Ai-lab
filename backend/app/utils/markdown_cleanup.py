"""Очистка Markdown-таблиц и артефактов MarkItDown перед извлечением поручений."""

from __future__ import annotations

import re

# Строка-разделитель markdown-таблицы: | --- | :--- |
TABLE_SEPARATOR_RE = re.compile(
    r"^\s*\|?\s*([\-\u2013\u2014:_\s|]+\|)+\s*$",
)
# Ячейка только из тире/двоеточий
EMPTY_CELL_RE = re.compile(r"^[\-\u2013\u2014:\s]+$")


def normalize_markdown_for_extraction(text: str) -> str:
    """Преобразует markdown-таблицы в обычный текст для AI и эвристики."""
    output_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            output_lines.append("")
            continue
        if TABLE_SEPARATOR_RE.match(stripped):
            continue
        if _line_is_markdown_table_row(stripped):
            sentence = markdown_table_row_to_text(stripped)
            if sentence:
                output_lines.append(sentence)
            continue
        output_lines.append(_collapse_inline_pipes(stripped))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(output_lines)).strip()


def markdown_table_row_to_text(row: str) -> str:
    """| A | B | C | → «A B C» одним предложением."""
    cells = [cell.strip() for cell in row.split("|")]
    cells = [c for c in cells if c and not EMPTY_CELL_RE.match(c)]
    cells = [_normalize_cell(c) for c in cells]
    if not cells:
        return ""
    return _join_cells_to_sentence(cells)


def sanitize_task_text(text: str) -> str:
    """Очистка поля «Задача» / «Ответственный» от остатков таблиц."""
    if not text or not text.strip():
        return ""

    cleaned = text.strip()
    if is_markdown_table_garbage(cleaned):
        cleaned = markdown_table_row_to_text(cleaned)

    cleaned = _collapse_inline_pipes(cleaned)
    # Артефакты нумерации страниц из PDF (2026767 2 и т.п.)
    cleaned = re.sub(r"^[\d\s]{5,15}(?=\s+[А-ЯA-Z«])", "", cleaned)
    cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def is_markdown_table_garbage(text: str) -> bool:
    if "|" not in text:
        return False
    if text.count("|") >= 3:
        return True
    if "---" in text and "|" in text:
        return True
    if TABLE_SEPARATOR_RE.match(text.strip()):
        return True
    return False


def is_valid_task_text(text: str) -> bool:
    """Отсечь мусор после очистки."""
    if len(text) < 15:
        return False
    if "|" in text:
        return False
    if re.fullmatch(r"[\d\s\-–—]+", text):
        return False
    # Слишком много коротких «слов» из ячеек таблицы без глагола
    words = text.split()
    if len(words) > 25 and not any(len(w) > 6 for w in words):
        return False
    return True


def _line_is_markdown_table_row(line: str) -> bool:
    return line.count("|") >= 2


def _collapse_inline_pipes(line: str) -> str:
    if line.count("|") < 2:
        return line
    return markdown_table_row_to_text(line) or re.sub(r"\s*\|\s*", " ", line).strip()


def _normalize_cell(cell: str) -> str:
    cell = cell.strip()
    if not (cell.startswith("«") and "»" in cell[1:]):
        cell = cell.strip("«»\"'")
    cell = re.sub(r"\s+", " ", cell)
    return cell


def _join_cells_to_sentence(cells: list[str]) -> str:
    """Склеить ячейки; lowercase-связки (просим, и) — без лишней точки между ними."""
    if not cells:
        return ""

    parts: list[str] = []
    for cell in cells:
        if not cell:
            continue
        if parts and _is_connector(cell):
            parts.append(cell.lower() if cell.islower() or len(cell) < 5 else cell)
        else:
            parts.append(cell)

    sentence = " ".join(parts)
    sentence = re.sub(r"\s+([,.;])", r"\1", sentence)
    sentence = re.sub(r"\s+", " ", sentence).strip()

    if sentence and sentence[-1] not in ".!?":
        sentence += "."

    return sentence


def _is_connector(word: str) -> bool:
    lower = word.lower().strip("()")
    return lower in {
        "и",
        "или",
        "а",
        "но",
        "просим",
        "прошу",
        "необходимо",
        "–",
        "—",
        "-",
    }
