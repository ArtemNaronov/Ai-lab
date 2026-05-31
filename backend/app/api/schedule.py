from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.schemas.schedule import ScheduleExportRequest, ScheduleRequest, ScheduleResponse
from app.services import export_service
from app.services import schedule as schedule_service
from app.utils.http import content_disposition_attachment

router = APIRouter()


@router.post("/schedule", response_model=ScheduleResponse)
async def schedule_endpoint(body: ScheduleRequest) -> ScheduleResponse:
    try:
        return schedule_service.generate_schedule(body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/schedule/export/excel")
async def schedule_export_excel_endpoint(body: ScheduleExportRequest) -> Response:
    content = export_service.schedule_to_excel_bytes(body.slots)
    download_name = body.filename if body.filename.endswith(".xlsx") else f"{body.filename}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": content_disposition_attachment(download_name)},
    )


@router.post("/schedule/export/csv")
async def schedule_export_csv_endpoint(body: ScheduleExportRequest) -> Response:
    content = export_service.schedule_to_csv_bytes(body.slots)
    download_name = body.filename if body.filename.endswith(".csv") else f"{body.filename}.csv"
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": content_disposition_attachment(download_name)},
    )
