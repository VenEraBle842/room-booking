from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.errors import InvalidData, NotFound
from app.models import Resource
from app.repositories import bookings, common

MOSCOW = ZoneInfo("Europe/Moscow")
PENDING_TTL = timedelta(minutes=15)


async def create(db, data):
    async with db.begin():
        return await common.insert(db, Resource(**data.model_dump()))


async def get(db, resource_id):
    room = await common.get_resource(db, resource_id)
    if room is None:
        raise NotFound()
    return room


async def listing(db, active, limit, offset):
    return await common.list_resources(db, active, limit, offset)


def free_slots(start, end, intervals):
    cursor = start
    for left, right in intervals:
        if cursor < left:
            yield {"starts_at": cursor, "ends_at": left}
        cursor = max(cursor, right)
    if cursor < end:
        yield {"starts_at": cursor, "ends_at": end}


async def availability(db, resource_id, day):
    room = await get(db, resource_id)
    if day.year in (1, 9999):
        raise InvalidData("date", "Дата за пределами поддерживаемого диапазона")
    start = datetime.combine(day, time.min, MOSCOW)
    end = start + timedelta(days=1)
    intervals = await bookings.busy_intervals(
        db, resource_id, start, end, datetime.now(UTC) - PENDING_TTL
    )
    return {
        "resource_id": resource_id,
        "date": day,
        "slots": list(free_slots(start, end, intervals)) if room.is_active else [],
    }
