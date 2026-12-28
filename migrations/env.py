import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import Settings
from app.models import Base


def migrate(connection=None):
    context.configure(
        connection=connection, url=Settings().database_url, target_metadata=Base.metadata
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_online():
    engine = create_async_engine(Settings().database_url)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    migrate()
else:
    asyncio.run(run_online())
