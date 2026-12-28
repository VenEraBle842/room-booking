from sqlalchemy import func, select, update

from app.models import Booking, IdempotencyKey
from app.repositories.common import page


async def by_key(db, user_id, key):
    return await db.get(IdempotencyKey, (user_id, key))


async def get(db, booking_id, lock=False):
    return await db.get(Booking, booking_id, with_for_update=lock)


async def list_own(db, user_id, resource_id, state, lower, upper, sort, limit, offset):
    query = select(Booking).where(Booking.user_id == user_id)
    if resource_id is not None:
        query = query.where(Booking.resource_id == resource_id)
    if state:
        query = query.where(Booking.status == state)
    if lower:
        query = query.where(Booking.starts_at >= lower)
    if upper:
        query = query.where(Booking.starts_at < upper)
    column = Booking.starts_at if sort.lstrip("-") == "starts_at" else Booking.created_at
    order = (column.desc(), Booking.id.desc()) if sort.startswith("-") else (column, Booking.id)
    return await page(db, query.order_by(*order), limit, offset)


async def expire(db, cutoff):
    await db.execute(
        update(Booking)
        .where(Booking.status == "pending", Booking.created_at <= cutoff)
        .values(status="cancelled")
    )


async def count_active(db, user_id, now):
    return await db.scalar(
        select(func.count())
        .select_from(Booking)
        .where(Booking.user_id == user_id, Booking.status != "cancelled", Booking.ends_at > now)
    )


async def busy_intervals(db, resource_id, start, end, cutoff):
    result = await db.execute(
        select(Booking.starts_at, Booking.ends_at)
        .where(
            Booking.resource_id == resource_id,
            Booking.starts_at < end,
            Booking.ends_at > start,
            (Booking.status == "confirmed")
            | ((Booking.status == "pending") & (Booking.created_at > cutoff)),
        )
        .order_by(Booking.starts_at)
    )
    return result.all()
