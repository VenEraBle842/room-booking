from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.calendar import Calendar
from app.errors import Forbidden, Unauthorized
from app.services.auth import identity


async def session(request: Request):
    async with request.app.state.sessions() as db:
        yield db


async def calendar(request: Request):
    return request.app.state.calendar


async def signing_key(request: Request):
    return request.app.state.settings.jwt_secret.get_secret_value()


Key = Annotated[str, Depends(signing_key)]


async def authenticated(
    key: Key,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
):
    if not credentials:
        raise Unauthorized()
    return identity(credentials.credentials, key)


async def user_id(user: Annotated[tuple[int, str], Depends(authenticated)]):
    return user[0]


async def admin_id(user: Annotated[tuple[int, str], Depends(authenticated)]):
    if user[1] != "admin":
        raise Forbidden()
    return user[0]


async def capped_limit(limit: Annotated[int, Query(ge=1)] = 20):
    return min(limit, 100)


DB = Annotated[AsyncSession, Depends(session)]
CalendarClient = Annotated[Calendar, Depends(calendar)]
UserId = Annotated[int, Depends(user_id)]
AdminId = Annotated[int, Depends(admin_id)]
Limit = Annotated[int, Depends(capped_limit)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]
