from fastapi import APIRouter

from app.schemas.spellcheck import SpellcheckRequest, SpellcheckResponse
from app.services import spellcheck as spellcheck_service

router = APIRouter()


@router.post("/spellcheck", response_model=SpellcheckResponse)
async def spellcheck_endpoint(body: SpellcheckRequest) -> SpellcheckResponse:
    return await spellcheck_service.check_spelling(body)
