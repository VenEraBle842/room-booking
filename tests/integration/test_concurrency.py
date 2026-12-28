import asyncio

import pytest

from tests.conftest import idem, slot

pytestmark = pytest.mark.asyncio


async def test_two_owners_one_slot(alice, bob, booking_payload):
    results = await asyncio.gather(
        *(client.post("/bookings", json=booking_payload, headers=idem()) for client in (alice, bob))
    )
    assert sorted(r.status_code for r in results) == [201, 409]
    assert next(r for r in results if r.status_code == 409).json()["error"]["code"] == "SLOT_TAKEN"


async def test_concurrent_limit(alice, resource):
    results = await asyncio.gather(
        *(
            alice.post("/bookings", json=slot(resource["id"], hour=h), headers=idem())
            for h in range(9, 15)
        )
    )
    assert sorted(r.status_code for r in results) == [201] * 5 + [409]
    assert (
        next(r for r in results if r.status_code == 409).json()["error"]["code"]
        == "BOOKING_LIMIT_REACHED"
    )


async def test_same_key_race_and_replay_after_change(alice, booking_payload):
    key = idem()

    async def send():
        result = await alice.post("/bookings", json=booking_payload, headers=key)
        assert result.status_code == 201
        return result.json()

    first, second = await asyncio.gather(send(), send())
    assert first == second
    assert (await alice.post(f"/bookings/{first['id']}/confirm")).status_code == 200
    assert await send() == first
