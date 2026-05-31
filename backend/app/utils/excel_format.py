"""Оформление Excel-листов (openpyxl)."""

from __future__ import annotations

from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

HEADER_FILL = PatternFill(fill_type="solid", fgColor="2563EB")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
BODY_FONT = Font(size=11)
THIN_BORDER = Border(
    left=Side(style="thin", color="D1D5DB"),
    right=Side(style="thin", color="D1D5DB"),
    top=Side(style="thin", color="D1D5DB"),
    bottom=Side(style="thin", color="D1D5DB"),
)

# Минимальная / максимальная ширина и переопределения по заголовку
DEFAULT_MIN_WIDTH = 10
DEFAULT_MAX_WIDTH = 50
COLUMN_WIDTH: dict[str, tuple[float, float]] = {
    "Препарат": (14, 22),
    "Приказ": (12, 18),
    "Дата": (12, 14),
    "Заявитель": (18, 36),
    "Тип документа": (14, 22),
    "Орган": (16, 28),
    "Ответственный": (18, 36),
    "Задача": (28, 72),
    "Срок": (12, 14),
    "Статус": (10, 14),
    "Риск": (28, 72),
    "№ животного": (14, 16),
    "Время": (10, 14),
}

WRAP_HEADERS = {"Задача", "Риск"}


def format_worksheet(ws: Worksheet) -> None:
    """Подогнать ширину колонок, закрепить шапку, базовые стили."""
    if ws.max_row < 1 or ws.max_column < 1:
        return

    _style_header_row(ws)
    _autosize_columns(ws)
    _style_body_cells(ws)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _style_header_row(ws: Worksheet) -> None:
    for cell in ws[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _style_body_cells(ws: Worksheet) -> None:
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=ws.max_column):
        for cell in row:
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            header = str(ws.cell(row=1, column=cell.column).value or "")
            wrap = header in WRAP_HEADERS
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=wrap,
                horizontal="left",
            )


def _autosize_columns(ws: Worksheet) -> None:
    for col_idx in range(1, ws.max_column + 1):
        letter = get_column_letter(col_idx)
        header = str(ws.cell(row=1, column=col_idx).value or "")
        min_w, max_w = COLUMN_WIDTH.get(header, (DEFAULT_MIN_WIDTH, DEFAULT_MAX_WIDTH))

        content_width = len(header)
        for row_idx in range(2, ws.max_row + 1):
            value = ws.cell(row=row_idx, column=col_idx).value
            if value is None:
                continue
            text = str(value)
            if header in WRAP_HEADERS:
                line_len = min(max(len(line) for line in _split_lines(text, 80)), max_w)
                content_width = max(content_width, line_len)
            else:
                content_width = max(content_width, len(text))

        ws.column_dimensions[letter].width = min(max(content_width + 2, min_w), max_w)


def _split_lines(text: str, width: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) <= width:
            current = f"{current} {word}"
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines
