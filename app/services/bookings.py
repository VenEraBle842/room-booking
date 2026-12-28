import asyncio
import hashlib
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.calendar import Calendar
from app.errors import Conflict, DomainError, Forbidden, InvalidData, NotFound
from app.models import Booking, IdempotencyKey
from app.repositories import bookings as repo
from app.repositories import common
from app.schemas import BookingResponse, CreateBookingRequest
from app.services import resources
from app.services.resources import MOSCOW, PENDING_TTL


def validate_interval(start, end, now):
    if start <= now:
        raise InvalidData("starts_at", "Начало должно быть в будущем")
    local = start.astimezone(MOSCOW)
    if local.minute % 15 or local.second or local.microsecond:
        raise InvalidData("starts_at", "Начало должно быть кратно 15 минутам")
    if not timedelta(minutes=15) <= end - start <= timedelta(hours=8):
        raise InvalidData("ends_at", "Длительность должна быть от 15 минут до 8 часов")


async def check_days(calendar: Calendar, start, end):
    first = start.astimezone(MOSCOW).date()
    last = (end - timedelta(microseconds=1)).astimezone(MOSCOW).date()
    stale = False
    for day in sorted({first, last}):
        working, fallback = await calendar.working_day(day)
        if not working:
            raise InvalidData("starts_at", "Бронь попадает на выходной", "NON_WORKING_DAY")
        stale |= fallback
    return stale


async def replay(db, user_id, key, digest):
    saved = await repo.by_key(db, user_id, key)
    if saved is None:
        return None
    if saved.request_hash != digest:
        raise Conflict("IDEMPOTENCY_MISMATCH", "Этот ключ уже использован для другого запроса")
    return BookingResponse.model_validate(saved.response_body)


async def create(
    db: AsyncSession, calendar: Calendar, user_id: int, key, data: CreateBookingRequest
):
    digest = hashlib.sha256(data.model_dump_json().encode()).hexdigest()
    async with db.begin():
        previous = await replay(db, user_id, key, digest)
        if previous:
            return previous
        room = await resources.get(db, data.resource_id)
        if not room.is_active:
            raise Conflict("RESOURCE_INACTIVE", "Переговорка неактивна")

    start, end = data.starts_at, data.ends_at
    validate_interval(start, end, datetime.now(UTC))
    # Не удерживаем соединение и блокировки во время сетевых запросов
    stale = await check_days(calendar, start, end)
    try:
        async with db.begin():
            await common.lock_user(db, user_id)
            previous = await replay(db, user_id, key, digest)
            if previous:
                return previous
            now = datetime.now(UTC)
            validate_interval(start, end, now)
            cutoff = now - PENDING_TTL
            await repo.expire(db, cutoff)
            if await repo.busy_intervals(db, data.resource_id, start, end, cutoff):
                raise Conflict("SLOT_TAKEN", "Это время уже занято")
            if await repo.count_active(db, user_id, now) >= 5:
                raise Conflict("BOOKING_LIMIT_REACHED", "Уже есть пять активных броней")
            row = await common.insert(
                db,
                Booking(
                    **data.model_dump(),
                    user_id=user_id,
                    status="pending",
                    created_at=now,
                    calendar_data_stale=stale,
                ),
            )
            response = BookingResponse.model_validate(row)
            await common.insert(
                db,
                IdempotencyKey(
                    user_id=user_id,
                    key=key,
                    request_hash=digest,
                    response_body=response.model_dump(mode="json"),
                ),
            )
            return response
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) == "23P01":
            raise Conflict("SLOT_TAKEN", "Это время уже занято") from None
        raise


async def listing(db, user_id, resource_id, state, lower, upper, sort, limit, offset):
    if sort not in ("starts_at", "-starts_at", "created_at", "-created_at"):
        raise DomainError("INVALID_REQUEST", "Недопустимое значение sort")
    return await repo.list_own(db, user_id, resource_id, state, lower, upper, sort, limit, offset)


async def get(db, user_id, booking_id, lock=False):
    row = await repo.get(db, booking_id, lock)
    if not row:
        raise NotFound()
    if row.user_id != user_id:
        raise Forbidden()
    return row


async def change(db, user_id, booking_id, target):
    async with db.begin():
        row = await get(db, user_id, booking_id, lock=True)
        now = datetime.now(UTC)
        expired = row.status == "pending" and row.created_at <= now - PENDING_TTL
        if expired:
            row.status = "cancelled"
        elif row.status == "cancelled" or row.status == target or row.starts_at <= now:
            raise Conflict("INVALID_BOOKING_STATE", "Переход в этот статус невозможен")
        else:
            row.status = target
    if expired:
        raise Conflict("BOOKING_EXPIRED", "Срок подтверждения истек")
    return row


async def expiration_loop(sessions):
    while True:
        try:
            async with sessions.begin() as db:
                await repo.expire(db, datetime.now(UTC) - PENDING_TTL)
        except (SQLAlchemyError, OSError):
            logging.getLogger(__name__).exception("Не удалось отменить просроченные брони")
        await asyncio.sleep(5)
