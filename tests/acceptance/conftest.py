"""Совместимость относительных импортов и изоляция сценариев через публичное API"""

import pytest
import pytest_asyncio

from tests.conftest import MSK, assert_error_shape, idem, next_working_day, slot
from tests.support import tracked_bookings

__all__ = ["MSK", "assert_error_shape", "idem", "next_working_day", "slot"]


@pytest_asyncio.fixture
async def alice(alice):
    async with tracked_bookings(alice):
        yield alice


@pytest.fixture
def booking_payload(request, booking_payload, resource):
    # Проверки отказа календаря должны запрашивать еще не закэшированную дату
    if "calendar" in request.fixturenames:
        return slot(resource["id"], day=next_working_day(35))
    return booking_payload
