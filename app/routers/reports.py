from fastapi import APIRouter, Response

from app.dependencies import DB, AdminId, Limit, Offset
from app.schemas import CreateReportRequest, Identifier, Page, ReportResponse, ReportSummary
from app.services import reports

router = APIRouter(prefix="/reports/usage")


@router.post("", operation_id="createUsageReport", status_code=201, response_model=ReportResponse)
async def create(data: CreateReportRequest, admin: AdminId, db: DB, response: Response):
    report = await reports.create(db, admin, data)
    response.headers["Location"] = f"/api/v1/reports/usage/{report.id}"
    return report


@router.get("", operation_id="listUsageReports", response_model=Page[ReportSummary])
async def listing(admin: AdminId, db: DB, limit: Limit, offset: Offset = 0):
    return await reports.listing(db, limit, offset)


@router.get("/{report_id}", operation_id="getUsageReport", response_model=ReportResponse)
async def get(report_id: Identifier, admin: AdminId, db: DB):
    return await reports.get(db, report_id)
