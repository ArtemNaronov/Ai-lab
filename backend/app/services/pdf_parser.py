"""PDF: извлечение поручений, сроков и рисков из регуляторных документов."""

from __future__ import annotations

import base64
import binascii
import logging
import re

from fastapi import HTTPException

from app.schemas.pdf import (
    DeadlineItem,
    DocumentCard,
    PdfExtractRequest,
    PdfExtractResponse,
    TaskItem,
)
from app.schemas.pdf_ai import PdfTaskExtractionResult
from app.services.ai_service import AIService, AIServiceError
from app.services.pdf_text_extractor import (
    MIN_TEXT_LENGTH,
    extract_tables_from_pdf,
    extract_text_from_pdf,
)
from app.utils.markdown_cleanup import (
    is_valid_task_text,
    normalize_markdown_for_extraction,
    sanitize_task_text,
)

logger = logging.getLogger(__name__)

PREVIEW_LENGTH = 3000
AI_CHUNK_SIZE = 14_000
AI_CHUNK_OVERLAP = 500
MAX_TASKS = 50

TASK_MARKERS = (
    "направить",
    "предоставить",
    "провести",
    "проинформировать",
    "обеспечить",
    "выполнить",
    "осуществить",
    "направляет",
    "предоставляет",
    "поручаем",
    "просим",
    "прошу",
    "обязан",
    "обязаны",
    "должен",
    "должна",
    "должны",
    "необходимо",
    "нужно",
    "следует",
    "вправе",
    "не позднее",
    "в срок",
    "проводит",
    "проинформирует",
    "направляет",
)

NUMBERED_ITEM_RE = re.compile(
    r"^\s*(?:\d{1,2}[.)]|\d{1,2}\.\d{1,2}[.)])\s+(.+)$",
    re.MULTILINE,
)
DEADLINE_RE = re.compile(
    r"(?:в срок до|не позднее|до)\s+(\d{2})[./](\d{2})[./](\d{4})",
    re.IGNORECASE,
)
ORG_RE = re.compile(r"(ООО|АО|ПАО|ФГБУ|ФГУ)\s+[^\n,;]{3,120}", re.IGNORECASE)

SYSTEM_PROMPT = """Ты эксперт по регуляторным PDF
(Россельхознадзор, уведомления, распоряжения).

ЦЕЛЬ: извлечь ВСЕ ПОРУЧЕНИЯ — кто, что сделать, срок.
НЕ делай пересказ. НЕ пропускай пункты списка.

JSON:
{
  "document": {
    "document_type": "",
    "authority": "",
    "order_number": "",
    "order_date": "YYYY-MM-DD или пусто",
    "drug_name": "",
    "applicant": ""
  },
  "tasks": [
    {
      "responsible": "организация",
      "task": "конкретное действие одним предложением",
      "deadline": "YYYY-MM-DD или null",
      "status": "new"
    }
  ],
  "risks": ["риски и последствия невыполнения"]
}

Правила:
- Каждый пункт 1., 2., 3. — отдельная задача в tasks.
- responsible: заявитель, ФГБУ ВГНКИ, Россельхознадзор и т.д.
- Минимум одна задача, если в тексте есть обязанности.
- Поле task — одно связное предложение на русском, БЕЗ символов | и без разметки таблиц."""


async def extract_pdf(request: PdfExtractRequest) -> PdfExtractResponse:
    logger.info("PDF task extraction: %s", request.filename)

    try:
        pdf_bytes = base64.b64decode(request.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Некорректный файл PDF") from exc

    if not pdf_bytes.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Файл не является PDF")

    raw_text, method = extract_text_from_pdf(pdf_bytes)
    text = normalize_markdown_for_extraction(raw_text)
    preview = text[:PREVIEW_LENGTH].strip()

    if len(text.strip()) < MIN_TEXT_LENGTH:
        return PdfExtractResponse(
            document=DocumentCard(),
            tasks=[],
            deadlines=[],
            risks=["Мало текста в PDF. Возможен скан — OCR будет добавлен позже."],
            raw_text_preview=preview,
            extraction_mode=method,
        )

    document = _parse_document_metadata(text)
    tasks: list[TaskItem] = []
    risks: list[str] = []
    extraction_mode = "эвристика"

    try:
        ai_result = await _extract_with_ai(text)
        document = _merge_documents([document, ai_result.document])
        tasks = _dedupe_tasks(ai_result.tasks)
        risks = ai_result.risks
        extraction_mode = "AI"
    except AIServiceError as exc:
        logger.warning("AI task extraction skipped: %s", exc)

    if not tasks:
        heuristic_tasks = extract_all_heuristic_tasks(text, pdf_bytes)
        tasks = _dedupe_tasks(heuristic_tasks)
        if extraction_mode == "AI":
            extraction_mode = "AI+эвристика"
        if not risks:
            risks = _parse_risks_heuristic(text)

    tasks = _sanitize_tasks(tasks)
    tasks = _fill_responsible(tasks, document)
    tasks = [t for t in tasks if is_valid_task_text(t.task)][:MAX_TASKS]
    deadlines = build_deadlines(tasks, document.drug_name)

    return PdfExtractResponse(
        document=document,
        tasks=tasks,
        deadlines=deadlines,
        risks=risks,
        raw_text_preview=preview,
        extraction_mode=extraction_mode,
    )


def extract_all_heuristic_tasks(text: str, pdf_bytes: bytes) -> list[TaskItem]:
    tasks: list[TaskItem] = []
    tasks.extend(_parse_numbered_tasks(text))
    tasks.extend(_parse_line_tasks(text))
    tasks.extend(_parse_obligation_sentences(text))
    tasks.extend(_parse_table_tasks(pdf_bytes))
    return tasks


async def _extract_with_ai(text: str) -> PdfTaskExtractionResult:
    service = AIService()
    chunks = _chunk_text(text)

    if len(chunks) == 1:
        return await service.structured_output(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=f"Текст документа (Markdown):\n\n{chunks[0]}",
            response_model=PdfTaskExtractionResult,
        )

    documents: list[DocumentCard] = []
    all_tasks: list[TaskItem] = []
    all_risks: list[str] = []

    for index, chunk in enumerate(chunks, start=1):
        part = await service.structured_output(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=(
                f"Фрагмент {index}/{len(chunks)}. "
                f"Извлеки ВСЕ поручения из Markdown:\n\n{chunk}"
            ),
            response_model=PdfTaskExtractionResult,
        )
        if any(part.document.model_dump().values()):
            documents.append(part.document)
        all_tasks.extend(part.tasks)
        all_risks.extend(part.risks)

    merged_doc = _merge_documents(documents) if documents else DocumentCard()
    return PdfTaskExtractionResult(
        document=merged_doc,
        tasks=_dedupe_tasks(all_tasks),
        risks=_dedupe_strings(all_risks),
    )


def _parse_document_metadata(text: str) -> DocumentCard:
    doc = DocumentCard()

    if "россельхознадзор" in text.lower():
        doc.authority = "Россельхознадзор"

    for pattern, label in (
        (r"уведомлени[ея]", "Уведомление"),
        (r"распоряжени[ея]", "Распоряжение"),
        (r"письм[оа]", "Письмо"),
        (r"приказ", "Приказ"),
    ):
        if re.search(pattern, text, re.IGNORECASE):
            doc.document_type = label
            break

    order_match = re.search(r"(?:№|N\s*o\.?|номер)\s*([0-9]+[-/0-9]*)", text, re.IGNORECASE)
    if order_match:
        doc.order_number = order_match.group(1)

    date_match = re.search(r"(\d{2})[./](\d{2})[./](\d{4})", text)
    if date_match:
        d, m, y = date_match.groups()
        doc.order_date = f"{y}-{m}-{d}"

    for drug_pattern in (
        r"[«\"]([^»\"]{2,60})[»\"]",
        r"препарат[а]?\s+([А-Яа-яA-Za-z0-9\-–]+)",
    ):
        drug_match = re.search(drug_pattern, text, re.IGNORECASE)
        if drug_match:
            doc.drug_name = drug_match.group(1).strip()
            break

    applicants = ORG_RE.findall(text)
    if applicants:
        first = ORG_RE.search(text)
        if first:
            doc.applicant = first.group(0).strip()

    return doc


def _parse_numbered_tasks(text: str) -> list[TaskItem]:
    tasks: list[TaskItem] = []
    for match in NUMBERED_ITEM_RE.finditer(text):
        body = match.group(1).strip()
        if len(body) < 15 or not _looks_like_task(body):
            continue
        tasks.append(_task_from_text(body))
    return tasks


def _parse_line_tasks(text: str) -> list[TaskItem]:
    tasks: list[TaskItem] = []
    for line in text.splitlines():
        line = line.strip()
        if len(line) < 15 or len(line) > 800:
            continue
        if _looks_like_task(line):
            tasks.append(_task_from_text(line))
    return tasks


def _parse_obligation_sentences(text: str) -> list[TaskItem]:
    tasks: list[TaskItem] = []
    normalized = re.sub(r"\s+", " ", text)
    for sentence in re.split(r"(?<=[.!?])\s+", normalized):
        sentence = sentence.strip()
        if 25 <= len(sentence) <= 600 and _looks_like_task(sentence):
            tasks.append(_task_from_text(sentence))
    return tasks


def _parse_table_tasks(pdf_bytes: bytes) -> list[TaskItem]:
    tasks: list[TaskItem] = []
    for key, value in extract_tables_from_pdf(pdf_bytes):
        for cell in (key, value):
            cell = cell.strip()
            if len(cell) >= 20 and _looks_like_task(cell):
                tasks.append(_task_from_text(cell))
    return tasks


def _task_from_text(text: str) -> TaskItem:
    clean = sanitize_task_text(text)
    responsible = ""
    org_match = ORG_RE.search(clean)
    if org_match:
        responsible = sanitize_task_text(org_match.group(0).strip())

    deadline = _extract_deadline(clean)
    return TaskItem(
        responsible=responsible,
        task=clean,
        deadline=deadline,
        status="new",
    )


def _sanitize_tasks(tasks: list[TaskItem]) -> list[TaskItem]:
    result: list[TaskItem] = []
    for task in tasks:
        clean_task = sanitize_task_text(task.task)
        if not is_valid_task_text(clean_task):
            continue
        clean_resp = sanitize_task_text(task.responsible) if task.responsible else ""
        result.append(
            task.model_copy(
                update={
                    "task": clean_task,
                    "responsible": clean_resp,
                },
            ),
        )
    return result


def _extract_deadline(text: str) -> str | None:
    match = DEADLINE_RE.search(text)
    if match:
        d, m, y = match.groups()
        return f"{y}-{m}-{d}"
    date_match = re.search(r"(\d{2})[./](\d{2})[./](\d{4})", text)
    if date_match:
        d, m, y = date_match.groups()
        return f"{y}-{m}-{d}"
    return None


def _looks_like_task(text: str) -> bool:
    lower = text.lower()
    return any(marker in lower for marker in TASK_MARKERS)


def _fill_responsible(tasks: list[TaskItem], document: DocumentCard) -> list[TaskItem]:
    default = document.applicant or document.authority or ""
    result: list[TaskItem] = []
    for task in tasks:
        if not task.responsible.strip() and default:
            result.append(task.model_copy(update={"responsible": default}))
        else:
            result.append(task)
    return result


def _parse_risks_heuristic(text: str) -> list[str]:
    risks: list[str] = []
    markers = ("подлежат изъятию", "несоответств", "ответственност", "санкц", "запрещ", "изъят")
    for sentence in re.split(r"[.!?]\s+", text):
        sentence = sentence.strip()
        if len(sentence) < 25:
            continue
        if any(m in sentence.lower() for m in markers):
            risks.append(sentence)
    return _dedupe_strings(risks)[:10]


def build_deadlines(tasks: list[TaskItem], drug_name: str) -> list[DeadlineItem]:
    return [
        DeadlineItem(date=task.deadline, drug_name=drug_name, task=task.task)
        for task in tasks
        if task.deadline
    ]


def _merge_documents(documents: list[DocumentCard]) -> DocumentCard:
    merged = DocumentCard()
    for doc in documents:
        for field in merged.model_fields:
            if not getattr(merged, field) and getattr(doc, field):
                setattr(merged, field, getattr(doc, field))
    return merged


def _chunk_text(text: str) -> list[str]:
    if len(text) <= AI_CHUNK_SIZE:
        return [text]
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + AI_CHUNK_SIZE, len(text))
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - AI_CHUNK_OVERLAP
    return chunks


def _dedupe_tasks(tasks: list[TaskItem]) -> list[TaskItem]:
    seen: set[str] = set()
    result: list[TaskItem] = []
    for task in tasks:
        if not task.task or len(task.task.strip()) < 10:
            continue
        key = re.sub(r"\s+", " ", task.task.strip().lower())[:220]
        if key in seen:
            continue
        seen.add(key)
        result.append(task)
    return result


def _dedupe_strings(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        normalized = re.sub(r"\s+", " ", item.strip().lower())
        if normalized and normalized not in seen:
            seen.add(normalized)
            result.append(item.strip())
    return result
