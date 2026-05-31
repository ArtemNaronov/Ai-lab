from pydantic import BaseModel, Field


class SpellcheckMistake(BaseModel):
    original: str
    corrected: str
    type: str


class SpellcheckRequest(BaseModel):
    text: str = Field(min_length=1)


class SpellcheckResponse(BaseModel):
    corrected_text: str
    mistakes: list[SpellcheckMistake]
    char_count: int
    chunks_count: int = 1
    sources: list[str] = Field(default_factory=list)
    ai_status: str = "disabled"  # used | failed | disabled
    ai_error: str = ""
