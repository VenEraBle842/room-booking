from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Resource, User


async def find_user(db: AsyncSession, username: str):
    return await db.scalar(select(User).where(User.username == username))


async def lock_user(db: AsyncSession, user_id: int):
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())


async def insert[T](db: AsyncSession, row: T) -> T:
    db.add(row)
    await db.flush()
    return row


async def page(db: AsyncSession, query, limit: int, offset: int):
    total = await db.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    rows = (await db.scalars(query.limit(limit).offset(offset))).all()
    return {
        "data": rows,
        "pagination": {
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": offset + len(rows) < total,
        },
    }


async def get_resource(db, resource_id):
    return await db.get(Resource, resource_id)


async def list_resources(db, active, limit, offset):
    query = select(Resource).order_by(Resource.id)
    if active is not None:
        query = query.where(Resource.is_active == active)
    return await page(db, query, limit, offset)
