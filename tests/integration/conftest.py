import pytest_asyncio

from tests.support import tracked_bookings


@pytest_asyncio.fixture
async def alice(alice):
    async with tracked_bookings(alice):
        yield alice


@pytest_asyncio.fixture
async def bob(bob):
    async with tracked_bookings(bob):
        yield bob
