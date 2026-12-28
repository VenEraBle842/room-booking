import asyncio
from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest

from app.calendar import Calendar
from app.errors import InvalidData
from app.services.bookings import check_days, validate_interval
from app.services.resources import free_slots


def test_free_intervals_clip_day():
    assert list(free_slots(0, 24, [(-1, 2), (2, 5), (8, 25)])) == [{"starts_at": 5, "ends_at": 8}]


@pytest.mark.parametrize("minutes", [15, 480])
def test_duration_boundaries(minutes):
    now = datetime(2026, 1, 1, tzinfo=UTC)
    start = now + timedelta(days=1)
    validate_interval(start, start + timedelta(minutes=minutes), now)


def test_nonzero_seconds():
    now = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(InvalidData):
        validate_interval(now + timedelta(seconds=1), now + timedelta(hours=1), now)


def test_midnight_excludes_next_day():
    calendar = AsyncMock()
    calendar.working_day.return_value = (True, False)
    start = datetime(2026, 1, 1, 20, tzinfo=UTC)
    asyncio.run(check_days(calendar, start, start + timedelta(hours=1)))
    calendar.working_day.assert_awaited_once_with(date(2026, 1, 1))


def test_calendar_cache_coalesces():
    async def run():
        client = AsyncMock()
        client.get.return_value = httpx.Response(200, text="1")
        calendar = Calendar(client, 60)
        results = await asyncio.gather(*(calendar.working_day(date(2026, 1, 5)) for _ in range(4)))
        assert results == [(False, False)] * 4
        client.get.assert_awaited_once_with("20260105")

    asyncio.run(run())


@pytest.mark.parametrize(
    "result,calls",
    [(httpx.Response(404), 1), (httpx.Response(503), 3), (httpx.ReadTimeout("timeout"), 3)],
)
def test_calendar_failure_is_not_cached(result, calls):
    async def run():
        client = AsyncMock()
        client.get.side_effect = [result] * calls + [httpx.Response(200, text="0")]
        calendar = Calendar(client, 60)
        day = date(2026, 1, 5)
        assert await calendar.working_day(day) == (True, True)
        assert client.get.await_count == calls
        assert await calendar.working_day(day) == (True, False)

    asyncio.run(run())


def test_expired_booking_cannot_be_confirmed(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    from app.errors import Conflict
    from app.services import bookings

    now = datetime.now(UTC)
    row = SimpleNamespace(
        status="pending",
        user_id=1,
        created_at=now - timedelta(minutes=16),
        starts_at=now + timedelta(hours=2),
    )
    db = MagicMock()
    monkeypatch.setattr(bookings.repo, "get", AsyncMock(return_value=row))
    with pytest.raises(Conflict) as exc:
        asyncio.run(bookings.change(db, 1, 1, "confirmed"))
    assert exc.value.code == "BOOKING_EXPIRED"
    assert row.status == "cancelled"
    db.begin.return_value.__aexit__.assert_awaited_once_with(None, None, None)


def test_worker_uses_fifteen_minute_cutoff_and_stops(monkeypatch):
    from unittest.mock import MagicMock

    from app.services import bookings

    sessions = MagicMock()
    expire = AsyncMock()
    monkeypatch.setattr(bookings.repo, "expire", expire)

    async def run():
        before = datetime.now(UTC) - timedelta(minutes=15)
        worker = asyncio.create_task(bookings.expiration_loop(sessions))
        await asyncio.sleep(0)
        worker.cancel()
        with pytest.raises(asyncio.CancelledError):
            await worker
        expire.assert_awaited_once()
        assert before <= expire.await_args.args[1] <= datetime.now(UTC) - timedelta(minutes=15)

    asyncio.run(run())
