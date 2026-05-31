from fastapi import APIRouter
from fastapi.responses import Response

from app.schemas.pdf import PdfExportRequest, PdfExtractRequest, PdfExtractResponse
from app.services import export_service, pdf_parser
from app.utils.http import content_disposition_attachment

router = APIRouter()


@router.post("/pdf/extract", response_model=PdfExtractResponse)
async def pdf_extract_endpoint(body: PdfExtractRequest) -> PdfExtractResponse:
    return await pdf_parser.extract_pdf(body)


@router.post("/pdf/export/excel")
async def pdf_export_excel_endpoint(body: PdfExportRequest) -> Response:
    content = export_service.pdf_analysis_to_excel_bytes(body)
    download_name = body.filename if body.filename.endswith(".xlsx") else f"{body.filename}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": content_disposition_attachment(download_name)},
    )
