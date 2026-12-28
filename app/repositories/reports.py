from sqlalchemy import and_, extract, func, select

from app.models import Booking, ReportItem, Resource, UsageReport
from app.repositories.common import page


def totals_query(start, end, cutoff):
    # Один снимок PostgreSQL для проверки pending и подсчета времени
    overlap = func.least(Booking.ends_at, end) - func.greatest(Booking.starts_at, start)
    seconds = func.sum(extract("epoch", overlap)).filter(Booking.status == "confirmed")
    pending = func.count(Booking.id).filter(
        Booking.status == "pending", Booking.created_at > cutoff
    )
    return (
        select(Resource.id, Resource.name, func.coalesce(seconds, 0), pending)
        .outerjoin(
            Booking,
            and_(
                Booking.resource_id == Resource.id,
                Booking.starts_at < end,
                Booking.ends_at > start,
                Booking.status != "cancelled",
            ),
        )
        .group_by(Resource.id)
        .order_by(Resource.id)
    )


async def totals(db, start, end, cutoff):
    return (await db.execute(totals_query(start, end, cutoff))).all()


async def listing(db, limit, offset):
    return await page(db, select(UsageReport).order_by(UsageReport.id.desc()), limit, offset)


async def get(db, report_id):
    return await db.get(UsageReport, report_id)


async def items(db, report_id):
    return (
        await db.scalars(
            select(ReportItem)
            .where(ReportItem.report_id == report_id)
            .order_by(ReportItem.resource_id)
        )
    ).all()


def save_items(db, rows):
    db.add_all(rows)
