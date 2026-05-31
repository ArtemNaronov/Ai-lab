from pydantic import BaseModel, Field

from app.schemas.pdf import DocumentCard, TaskItem


class PdfTaskExtractionResult(BaseModel):
    document: DocumentCard = Field(default_factory=DocumentCard)
    tasks: list[TaskItem] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
