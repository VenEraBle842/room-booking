"""Создает демонстрационные учетные записи из учебного контракта"""

import asyncio

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.models import User
from app.services.auth import hasher


async def seed():
    engine = create_async_engine(Settings().database_url)
    try:
        async with engine.begin() as connection:
            for name in ("alice", "bob", "admin"):
                digest = await asyncio.to_thread(hasher.hash, f"{name}-secret")
                await connection.execute(
                    insert(User)
                    .values(
                        username=name,
                        password_hash=digest,
                        role="admin" if name == "admin" else "employee",
                    )
                    .on_conflict_do_nothing(index_elements=["username"])
                )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
