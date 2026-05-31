
from pydantic import BaseModel, Field


class DocumentCard(BaseModel):
    document_type: str = ""
    authority: str = ""
    order_number: str = ""
    order_date: str = ""
    drug_name: str = ""
    applicant: str = ""


class TaskItem(BaseModel):
    responsible: str = ""
    task: str = ""
    deadline: str | None = None
    status: str = "new"

    model_config = {"extra": "ignore"}


class DeadlineItem(BaseModel):
    date: str = ""
    drug_name: str = ""
    task: str = ""


class PdfExtractRequest(BaseModel):
    filename: str
    content_base64: str = Field(min_length=1)


class PdfExtractResponse(BaseModel):
    document: DocumentCard
    tasks: list[TaskItem] = Field(default_factory=list)
    deadlines: list[DeadlineItem] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    raw_text_preview: str = ""
    extraction_mode: str = "эвристика"


class PdfExportRequest(BaseModel):
    filename: str = "porucheniya.xlsx"
    document: DocumentCard
    tasks: list[TaskItem] = Field(default_factory=list)
    deadlines: list[DeadlineItem] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
