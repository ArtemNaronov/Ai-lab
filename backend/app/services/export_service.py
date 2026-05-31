"""Excel/CSV export via pandas + openpyxl."""

from __future__ import annotations

import io

import pandas as pd

from app.schemas.pdf import PdfExportRequest
from app.schemas.schedule import ScheduleSlot
from app.utils.excel_format import format_worksheet


def _write_formatted_excel(sheets: dict[str, pd.DataFrame]) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet_name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=sheet_name, index=False)
            format_worksheet(writer.sheets[sheet_name])
    return buffer.getvalue()


def pdf_analysis_to_excel_bytes(payload: PdfExportRequest) -> bytes:
    doc = payload.document
    drug = doc.drug_name or "—"

    documents_df = pd.DataFrame(
        [
            {
                "Препарат": drug,
                "Приказ": doc.order_number or "—",
                "Дата": doc.order_date or "—",
                "Заявитель": doc.applicant or "—",
                "Тип документа": doc.document_type or "—",
                "Орган": doc.authority or "—",
            },
        ],
    )

    task_columns = ["Препарат", "Ответственный", "Задача", "Срок", "Статус"]
    if payload.tasks:
        tasks_df = pd.DataFrame(
            [
                {
                    "Препарат": drug,
                    "Ответственный": task.responsible or "—",
                    "Задача": task.task,
                    "Срок": task.deadline or "—",
                    "Статус": task.status,
                }
                for task in payload.tasks
            ],
        )
    else:
        tasks_df = pd.DataFrame(
            [
                {
                    "Препарат": drug,
                    "Ответственный": "—",
                    "Задача": "Поручения не найдены — проверьте PDF или режим извлечения",
                    "Срок": "—",
                    "Статус": "—",
                },
            ],
            columns=task_columns,
        )

    if payload.deadlines:
        deadlines_rows = [
            {
                "Дата": item.date,
                "Препарат": item.drug_name or drug,
                "Задача": item.task,
            }
            for item in payload.deadlines
        ]
    else:
        deadlines_rows = [
            {
                "Дата": task.deadline,
                "Препарат": drug,
                "Задача": task.task,
            }
            for task in payload.tasks
            if task.deadline
        ]

    deadlines_df = pd.DataFrame(deadlines_rows)

    sheets: dict[str, pd.DataFrame] = {
        "Документы": documents_df,
        "Поручения": tasks_df,
        "Контроль сроков": deadlines_df,
    }
    if payload.risks:
        sheets["Риски"] = pd.DataFrame({"Риск": payload.risks})

    return _write_formatted_excel(sheets)


def _schedule_dataframe(slots: list[ScheduleSlot]) -> pd.DataFrame:
    return pd.DataFrame(
        [{"№ животного": slot.animal_index, "Время": slot.scheduled_at} for slot in slots],
    )


def schedule_to_excel_bytes(slots: list[ScheduleSlot]) -> bytes:
    return _write_formatted_excel({"Расписание": _schedule_dataframe(slots)})


def schedule_to_csv_bytes(slots: list[ScheduleSlot]) -> bytes:
    buffer = io.BytesIO()
    _schedule_dataframe(slots).to_csv(buffer, index=False, encoding="utf-8-sig")
    return buffer.getvalue()
