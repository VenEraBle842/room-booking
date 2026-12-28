import asyncio
import random
from datetime import date
from time import monotonic

import httpx


class Calendar:
    def __init__(self, client: httpx.AsyncClient, ttl: int):
        self.client = client
        self.ttl = ttl
        self.cache: dict[date, tuple[float, bool]] = {}
        self.locks: dict[date, asyncio.Lock] = {}

    async def working_day(self, day: date) -> tuple[bool, bool]:
        """Возвращает признак рабочего дня и признак резервного расчета"""
        async with self.locks.setdefault(day, asyncio.Lock()):
            cached = self.cache.get(day)
            if cached and cached[0] > monotonic():
                return cached[1], False
            for attempt in range(3):
                try:
                    response = await self.client.get(day.strftime("%Y%m%d"))
                except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError):
                    pass
                else:
                    if response.is_success and response.text.strip() in ("0", "1"):
                        working = response.text.strip() == "0"
                        self.cache[day] = monotonic() + self.ttl, working
                        return working, False
                    if not response.is_server_error:
                        break
                if attempt < 2:
                    await asyncio.sleep(0.1 * 2**attempt + random.uniform(0, 0.05))
            return day.weekday() < 5, True
