from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/export/{export_id}")
async def get_export(export_id: str) -> dict[str, str]:
    raise HTTPException(
        status_code=501,
        detail=f"Экспорт {export_id} ещё не реализован",
    )
