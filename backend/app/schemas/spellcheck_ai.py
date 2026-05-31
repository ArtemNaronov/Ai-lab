from pydantic import BaseModel, Field

from app.schemas.spellcheck import SpellcheckMistake


class SpellcheckAiResult(BaseModel):
    corrected_text: str
    mistakes: list[SpellcheckMistake] = Field(default_factory=list)


class SpellcheckChunkResult(BaseModel):
    corrected_fragment: str
    mistakes: list[SpellcheckMistake] = Field(default_factory=list)
