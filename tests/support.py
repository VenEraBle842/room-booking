from contextlib import asynccontextmanager


@asynccontextmanager
async def tracked_bookings(client):
    """Отменяем только брони, созданные этим клиентом в текущем тесте"""
    created = set()

    async def remember(response):
        if response.status_code == 201 and response.request.url.path.endswith("/bookings"):
            await response.aread()
            created.add(response.json()["id"])

    hooks = client.event_hooks["response"]
    hooks.append(remember)
    try:
        yield
    finally:
        hooks.remove(remember)
        for booking_id in created:
            result = await client.post(f"/bookings/{booking_id}/cancel")
            assert result.status_code in (200, 409)
