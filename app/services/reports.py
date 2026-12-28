from datetime import UTC, datetime

from app.errors import Conflict, InvalidData, NotFound
from app.models import ReportItem, UsageReport
from app.repositories import common
from app.repositories import reports as repo
from app.schemas import ReportResponse, ReportSummary, UsageItem
from app.services.resources import PENDING_TTL


def response(report, rows):
    items = [
        UsageItem(
            resource_id=row.resource_id,
            resource_name=row.resource_name,
            occupied_hours=float(row.occupied_seconds / 3600),
        )
        for row in rows
    ]
    return ReportResponse(**ReportSummary.model_validate(report).model_dump(), items=items)


async def create(db, user_id, data):
    if data.period_start >= data.period_end:
        raise InvalidData("period_end", "Конец периода должен быть позже начала")
    async with db.begin():
        totals = await repo.totals(
            db, data.period_start, data.period_end, datetime.now(UTC) - PENDING_TTL
        )
        if any(pending for _, _, _, pending in totals):
            raise Conflict("REPORT_PENDING_BOOKINGS", "В периоде есть неподтвержденные брони")
        report = await common.insert(db, UsageReport(**data.model_dump(), created_by=user_id))
        rows = [
            ReportItem(
                report_id=report.id, resource_id=room, resource_name=name, occupied_seconds=seconds
            )
            for room, name, seconds, _ in totals
        ]
        repo.save_items(db, rows)
        return response(report, rows)


async def get(db, report_id):
    report = await repo.get(db, report_id)
    if report is None:
        raise NotFound()
    return response(report, await repo.items(db, report_id))


async def listing(db, limit, offset):
    return await repo.listing(db, limit, offset)
